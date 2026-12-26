#!/usr/bin/env python3
"""
Convert data/raw/pereira_barreto.osm into a clean Eclipse SUMO network (net/pereira_barreto.net.xml)
and export data/processed/corridor_topology.json with:
  - Continuous NB and SB spines along Av. Pereira Barreto (~2.3-2.4 km)
  - Corredor ABD exclusive busway edges inside the corridor
  - Ordered signalized intersections (North -> South) with clean separation of:
      main_veh_links, abd_bus_links, cross_veh_links, ped_links
  - Validated cross-street vehicle routes (cross-to-cross and cross-to-corridor)
  - Validated pedestrian routes crossing Av. Pereira Barreto at signalized intersections
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import sumolib

ROOT = Path(__file__).resolve().parent.parent
OSM_FILE = ROOT / "data" / "raw" / "pereira_barreto.osm"
NET_FILE = ROOT / "net" / "pereira_barreto.net.xml"
TOPO_FILE = ROOT / "data" / "processed" / "corridor_topology.json"


def haversine_m(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def build_net() -> None:
    if not OSM_FILE.exists():
        raise FileNotFoundError(f"Missing {OSM_FILE}; run scripts/fetch_real_data.py first.")
    NET_FILE.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        "netconvert",
        "--osm-files", str(OSM_FILE),
        "--output-file", str(NET_FILE),
        "--geometry.remove", "true",
        "--ramps.guess", "true",
        "--junctions.join", "true",
        "--junctions.join-dist", "30",
        "--tls.join", "true",
        "--tls.join-dist", "45",
        "--tls.default-type", "static",
        "--tls.layout", "opposites",
        "--tls.cycle.time", "90",
        "--tls.yellow.time", "3",
        "--tls.allred.time", "2",
        "--output.street-names", "true",
        "--sidewalks.guess", "true",
        "--crossings.guess", "true",
        "--keep-edges.by-vclass", "passenger,bus,pedestrian",
        "--remove-edges.isolated", "true",
        "--no-warnings", "false",
    ]
    print("Running netconvert...")
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        print(proc.stdout)
        print(proc.stderr, file=sys.stderr)
        raise RuntimeError(f"netconvert failed with code {proc.returncode}")
    print(f"Built {NET_FILE} ({NET_FILE.stat().st_size:,} bytes)")


def extract_topology() -> dict:
    net = sumolib.net.readNet(str(NET_FILE), withPrograms=True, withInternal=True)

    loc = {}
    for _, elem in ET.iterparse(str(NET_FILE), events=("start",)):
        if elem.tag == "location":
            loc = dict(elem.attrib)
            break
    o_min_x, o_min_y, o_max_x, o_max_y = [float(v) for v in loc["origBoundary"].split(",")]
    c_min_x, c_min_y, c_max_x, c_max_y = [float(v) for v in loc["convBoundary"].split(",")]

    def xy_to_lonlat(x: float, y: float) -> tuple[float, float]:
        lon = o_min_x + (x - c_min_x) / (c_max_x - c_min_x) * (o_max_x - o_min_x)
        lat = o_min_y + (y - c_min_y) / (c_max_y - c_min_y) * (o_max_y - o_min_y)
        return lon, lat

    pb_edges = []
    abd_edges = []
    for e in net.getEdges():
        if e.isSpecial():
            continue
        name = (e.getName() or "").strip()
        lname = name.lower()
        s_lon, s_lat = xy_to_lonlat(*e.getFromNode().getCoord())
        e_lon, e_lat = xy_to_lonlat(*e.getToNode().getCoord())
        direction = "SB" if e_lat < s_lat else "NB"

        if lname == "avenida pereira barreto" and e.allows("passenger"):
            pb_edges.append(
                {
                    "id": e.getID(),
                    "name": name,
                    "direction": direction,
                    "length_m": round(e.getLength(), 1),
                    "lanes": e.getLaneNumber(),
                    "speed_ms": round(e.getSpeed(), 2),
                    "start_lat": round(s_lat, 6),
                    "start_lon": round(s_lon, 6),
                    "end_lat": round(e_lat, 6),
                    "end_lon": round(e_lon, 6),
                }
            )
        elif "abd" in lname and e.allows("bus"):
            abd_edges.append(
                {
                    "id": e.getID(),
                    "name": name,
                    "direction": direction,
                    "length_m": round(e.getLength(), 1),
                    "lanes": e.getLaneNumber(),
                    "speed_ms": round(e.getSpeed(), 2),
                }
            )

    pb_edge_ids = {e["id"] for e in pb_edges}
    abd_edge_ids = {e["id"] for e in abd_edges}

    def longest_pb_chain(direction: str) -> list[str]:
        dir_edges = [e for e in pb_edges if e["direction"] == direction]
        if not dir_edges:
            return []
        starts = sorted(dir_edges, key=lambda e: -e["start_lat"] if direction == "SB" else e["start_lat"])[:6]
        ends = sorted(dir_edges, key=lambda e: e["end_lat"] if direction == "SB" else -e["end_lat"])[:6]
        best_path: list[str] = []
        best_pb_len = 0.0
        for s in starts:
            se = net.getEdge(s["id"])
            for t in ends:
                te = net.getEdge(t["id"])
                path, _ = net.getShortestPath(se, te, vClass="passenger")
                if not path:
                    continue
                pb_len = sum(pe.getLength() for pe in path if pe.getID() in pb_edge_ids)
                if pb_len > best_pb_len:
                    best_pb_len = pb_len
                    best_path = [pe.getID() for pe in path]
        return best_path

    sb_spine = longest_pb_chain("SB")
    nb_spine = longest_pb_chain("NB")
    spine_set = set(sb_spine) | set(nb_spine)

    # Extract real Corredor ABD trolleybus spines (100% pure bus-only median roadway for NB)
    def pure_abd_bfs(start_id: str, end_id: str) -> list[str]:
        if start_id not in abd_edge_ids or end_id not in abd_edge_ids:
            return []
        from collections import deque

        q = deque([[start_id]])
        seen = {start_id}
        while q:
            path = q.popleft()
            cur = path[-1]
            if cur == end_id:
                return path
            for nxt in net.getEdge(cur).getOutgoing():
                nid = nxt.getID()
                if nid in abd_edge_ids and nid not in seen:
                    seen.add(nid)
                    q.append(path + [nid])
        return []

    def build_abd_spine(start_id: str, end_id: str) -> list[str]:
        if not net.hasEdge(start_id) or not net.hasEdge(end_id):
            return []
        path, _ = net.getShortestPath(net.getEdge(start_id), net.getEdge(end_id), vClass="bus")
        return [pe.getID() for pe in path] if path else []

    # NB: Av. Lauro Gomes (286526565#1) -> Av. Ramiro Colleoni (730913826#1) 100% on pure Corredor ABD median
    abd_nb_spine = pure_abd_bfs("286526565#1", "730913826#1")
    if not abd_nb_spine:
        abd_nb_spine = build_abd_spine("286526565#1", "730913826#1")
    # SB: OSM maps the central Corredor ABD median as one-way NB north of S08 (Rua Caminho do Pilar);
    # keep SB trolleybuses cleanly on the continuous SB corridor spine without artificial U-turns at S09.
    abd_sb_spine = list(sb_spine)

    # Identify signalized intersections touching the active NB/SB spines
    corridor_tls = []
    cross_approach_edges: dict[str, dict] = {}
    cross_routes: list[dict] = []
    ped_routes: list[dict] = []

    for tls in net.getTrafficLights():
        tls_id = tls.getID()
        conns = tls.getConnections()
        in_edges = {c[0].getEdge() for c in conns if not c[0].getEdge().isSpecial()}
        touches_spine = any(e.getID() in spine_set for e in in_edges)
        if not touches_spine:
            continue

        nodes = {c[0].getEdge().getToNode() for c in conns if not c[0].getEdge().isSpecial()}
        xs = [n.getCoord()[0] for n in nodes]
        ys = [n.getCoord()[1] for n in nodes]
        cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
        lon, lat = xy_to_lonlat(cx, cy)

        main_veh_links, abd_bus_links, cross_veh_links, ped_links = set(), set(), set(), set()
        cross_names = set()
        in_cross_objs, out_cross_objs, out_main_objs = set(), set(), set()
        ped_walk_edges = set()

        for in_lane, out_lane, link_idx in conns:
            ie = in_lane.getEdge()
            oe = out_lane.getEdge()
            if ie.isSpecial() or oe.isSpecial() or ie.getFunction() == "crossing" or oe.getFunction() == "crossing":
                ped_links.add(link_idx)
                continue
            if ie.getID() in pb_edge_ids:
                main_veh_links.add(link_idx)
                if oe.allows("passenger") and oe.getID() in pb_edge_ids:
                    out_main_objs.add(oe)
            elif ie.getID() in abd_edge_ids:
                abd_bus_links.add(link_idx)
            else:
                cross_veh_links.add(link_idx)
                cname = (ie.getName() or "").strip()
                if cname:
                    cross_names.add(cname)
                if ie.allows("passenger"):
                    in_cross_objs.add(ie)
                    cross_approach_edges[ie.getID()] = {
                        "id": ie.getID(),
                        "name": cname or ie.getID(),
                        "tls_id": tls_id,
                        "length_m": round(ie.getLength(), 1),
                        "lanes": ie.getLaneNumber(),
                    }
                if oe.allows("passenger") and oe.getID() not in pb_edge_ids and oe.getID() not in abd_edge_ids:
                    out_cross_objs.add(oe)
            if ie.allows("pedestrian"):
                ped_walk_edges.add(ie)
            if oe.allows("pedestrian"):
                ped_walk_edges.add(oe)

        # Build verified cross-street vehicle routes (starting 1 edge upstream if possible for realistic queue buffer)
        seen_pairs = set()
        for ie in sorted(in_cross_objs, key=lambda x: x.getID()):
            upstreams = [
                u for u in ie.getIncoming()
                if not u.isSpecial() and u.allows("passenger")
                and u.getID() not in pb_edge_ids and u.getID() not in abd_edge_ids
                and u.getID() != ie.getID()
            ]
            start_e = upstreams[0] if upstreams else ie
            # Track upstream approach edge too if it feeds directly into cross-street queue
            if start_e.getID() not in cross_approach_edges:
                cross_approach_edges[start_e.getID()] = {
                    "id": start_e.getID(),
                    "name": (start_e.getName() or start_e.getID()).strip(),
                    "tls_id": tls_id,
                    "length_m": round(start_e.getLength(), 1),
                    "lanes": start_e.getLaneNumber(),
                }

            # Targets: cross-to-cross straight/turn first, then cross-to-main-avenue merges
            targets = sorted(out_cross_objs, key=lambda x: x.getID()) + sorted(out_main_objs, key=lambda x: x.getID())
            for oe in targets:
                if (start_e.getID(), oe.getID()) in seen_pairs or start_e.getID() == oe.getID():
                    continue
                path, _ = net.getShortestPath(start_e, oe, vClass="passenger")
                if path and ie in path and 2 <= len(path) <= 5:
                    # Verify edge-to-edge legality (no u-turn loops, no micro-stub median deadlock edges < 12m)
                    eids = [pe.getID() for pe in path]
                    min_edge_len = min(pe.getLength() for pe in path)
                    if len(eids) == len(set(eids)) and min_edge_len >= 12.0:
                        seen_pairs.add((start_e.getID(), oe.getID()))
                        cross_routes.append(
                            {
                                "id": f"cross_{len(cross_routes):03d}",
                                "tls_id": tls_id,
                                "street": (ie.getName() or ie.getID()).strip(),
                                "kind": "cross_through" if oe in out_cross_objs else "cross_to_main",
                                "edges": eids,
                            }
                        )
                        if len([r for r in cross_routes if r["tls_id"] == tls_id]) >= 5:
                            break
            if len([r for r in cross_routes if r["tls_id"] == tls_id]) >= 5:
                break

        # Build physically verified pedestrian crossing pairs (walkingarea -> signalized crossing -> walkingarea)
        if ped_links:
            crossings = set()
            for il, ol, idx in conns:
                if idx in ped_links and ol.getEdge().getFunction() == "crossing":
                    crossings.add(ol.getEdge())
            seen_ped = set()
            for ce in sorted(crossings, key=lambda x: x.getID()):
                in_was = list(ce.getIncoming().keys())
                out_was = list(ce.getOutgoing().keys())
                from_norm, to_norm = [], []
                for wa in in_was:
                    for e in list(wa.getIncoming().keys()) + list(wa.getOutgoing().keys()):
                        if not e.isSpecial() and e.allows("pedestrian") and e.getLength() >= 10.0:
                            from_norm.append(e)
                for wa in out_was:
                    for e in list(wa.getIncoming().keys()) + list(wa.getOutgoing().keys()):
                        if not e.isSpecial() and e.allows("pedestrian") and e.getLength() >= 10.0:
                            to_norm.append(e)
                added_here = 0
                for fe in sorted(from_norm, key=lambda x: x.getID()):
                    for te in sorted(to_norm, key=lambda x: x.getID()):
                        if fe.getID() == te.getID() or fe.getID().lstrip("-") == te.getID().lstrip("-"):
                            continue
                        pair = (fe.getID(), te.getID())
                        if pair in seen_ped:
                            continue
                        seen_ped.add(pair)
                        ped_routes.append(
                            {
                                "id": f"ped_{len(ped_routes):03d}",
                                "tls_id": tls_id,
                                "crossing_edge": ce.getID(),
                                "from_edge": fe.getID(),
                                "to_edge": te.getID(),
                            }
                        )
                        # Also add return crossing direction
                        rev = (te.getID(), fe.getID())
                        if rev not in seen_ped:
                            seen_ped.add(rev)
                            ped_routes.append(
                                {
                                    "id": f"ped_{len(ped_routes):03d}",
                                    "tls_id": tls_id,
                                    "crossing_edge": ce.getID(),
                                    "from_edge": te.getID(),
                                    "to_edge": fe.getID(),
                                }
                            )
                        added_here += 1
                        break
                    if added_here >= 2:
                        break

        progs = tls.getPrograms()
        prog0 = next(iter(progs.values())) if progs else None
        phases = [{"duration": round(ph.duration, 1), "state": ph.state} for ph in prog0.getPhases()] if prog0 else []

        corridor_tls.append(
            {
                "tls_id": tls_id,
                "lat": round(lat, 6),
                "lon": round(lon, 6),
                "x": round(cx, 2),
                "y": round(cy, 2),
                "cross_streets": sorted(cross_names),
                "main_veh_links": sorted(main_veh_links),
                "abd_bus_links": sorted(abd_bus_links),
                "cross_veh_links": sorted(cross_veh_links),
                "ped_links": sorted(ped_links),
                "num_links": len(phases[0]["state"]) if phases else 0,
                "raw_cycle_s": round(sum(p["duration"] for p in phases), 1),
                "default_phases": phases,
            }
        )

    # Sort North -> South along Av. Pereira Barreto
    corridor_tls.sort(key=lambda x: -x["lat"])
    cum_m = 0.0
    for idx, t in enumerate(corridor_tls):
        if idx > 0:
            prev = corridor_tls[idx - 1]
            step_m = haversine_m(prev["lon"], prev["lat"], t["lon"], t["lat"])
            cum_m += step_m
            t["dist_from_prev_m"] = round(step_m, 1)
        else:
            t["dist_from_prev_m"] = 0.0
        t["cum_dist_m"] = round(cum_m, 1)
        t["label"] = (
            " / ".join(t["cross_streets"][:2])
            if t["cross_streets"]
            else f"Corridor Signal #{idx + 1}"
        )

    # Identify main corridor & Corredor ABD incoming/outgoing lanes + explicit NB/SB/ABD through links per TLS
    nb_set = set(nb_spine)
    sb_set = set(sb_spine)
    abd_nb_set = set(abd_nb_spine)
    abd_sb_set = set(abd_sb_spine)
    # Helper: walk upstream/downstream along ordered spines to build multi-edge 160m detection & 120m spillover guard zones
    def spine_neighbors(edge_id: str, spines: list[list[str]], max_dist_m: float, direction: str) -> list[tuple[str, float]]:
        out: dict[str, float] = {}
        for sp in spines:
            if edge_id not in sp:
                continue
            idx = sp.index(edge_id)
            cum = 0.0
            cur_i = idx
            while True:
                eid = sp[cur_i]
                if eid not in out or cum < out[eid]:
                    out[eid] = round(cum, 1)
                cum += net.getEdge(eid).getLength()
                if cum >= max_dist_m:
                    break
                cur_i = cur_i - 1 if direction == "up" else cur_i + 1
                if cur_i < 0 or cur_i >= len(sp):
                    break
        return sorted(out.items(), key=lambda kv: kv[1])

    for t in corridor_tls:
        tls = net.getTLSSecure(t["tls_id"])
        in_main_lanes, out_main_lanes = set(), set()
        in_abd_lanes, out_abd_lanes = set(), set()
        in_abd_edges, in_main_edges = set(), set()
        out_abd_edges, out_main_edges = set(), set()
        nb_thru_links, sb_thru_links = set(), set()
        abd_nb_links, abd_sb_links = set(), set()
        for il, ol, li in tls.getConnections():
            if not (il.allows("bus") or il.allows("passenger")):
                continue
            ie_id, oe_id = il.getEdge().getID(), ol.getEdge().getID()
            if ie_id in pb_edge_ids or ie_id in abd_edge_ids:
                in_main_lanes.add(il.getID())
                in_main_edges.add(ie_id)
            if oe_id in pb_edge_ids or oe_id in abd_edge_ids:
                out_main_lanes.add(ol.getID())
                out_main_edges.add(oe_id)
            if ie_id in abd_edge_ids and il.allows("bus"):
                in_abd_lanes.add(il.getID())
                in_abd_edges.add(ie_id)
            if oe_id in abd_edge_ids and ol.allows("bus"):
                out_abd_lanes.add(ol.getID())
                out_abd_edges.add(oe_id)
            if ie_id in nb_set and oe_id in nb_set:
                nb_thru_links.add(li)
            if ie_id in sb_set and oe_id in sb_set:
                sb_thru_links.add(li)
            if ie_id in abd_nb_set and oe_id in abd_nb_set:
                abd_nb_links.add(li)
            if ie_id in abd_sb_set and oe_id in abd_sb_set:
                abd_sb_links.add(li)

        # Build multi-edge upstream detection lanes (up to 160m upstream so 3m stubs at S08 never blind TSP)
        abd_det: dict[str, float] = {}
        for ie_id in in_abd_edges:
            for eid, extra_d in spine_neighbors(ie_id, [abd_nb_spine], 160.0, "up"):
                for ln in net.getEdge(eid).getLanes():
                    if ln.allows("bus") and (ln.getID() not in abd_det or extra_d < abd_det[ln.getID()]):
                        abd_det[ln.getID()] = extra_d

        main_det: dict[str, float] = {}
        for ie_id in in_main_edges:
            for eid, extra_d in spine_neighbors(ie_id, [nb_spine, sb_spine], 160.0, "up"):
                for ln in net.getEdge(eid).getLanes():
                    if ln.allows("bus") and (ln.getID() not in main_det or extra_d < main_det[ln.getID()]):
                        main_det[ln.getID()] = extra_d

        # Build multi-edge downstream spillover guard lanes (up to 120m downstream receiving block)
        down_guard: set[str] = set(out_main_lanes) | set(out_abd_lanes)
        for oe_id in out_main_edges | out_abd_edges:
            for eid, _ in spine_neighbors(oe_id, [abd_nb_spine, nb_spine, sb_spine], 120.0, "down"):
                for ln in net.getEdge(eid).getLanes():
                    if ln.allows("bus") or ln.allows("passenger"):
                        down_guard.add(ln.getID())

        t["main_incoming_lanes"] = sorted(in_main_lanes)
        t["main_outgoing_lanes"] = sorted(out_main_lanes)
        t["abd_incoming_lanes"] = sorted(in_abd_lanes)
        t["abd_outgoing_lanes"] = sorted(out_abd_lanes)
        t["abd_detect_lanes"] = [{"lane": k, "extra_dist_m": v} for k, v in sorted(abd_det.items(), key=lambda x: (x[1], x[0]))]
        t["main_detect_lanes"] = [{"lane": k, "extra_dist_m": v} for k, v in sorted(main_det.items(), key=lambda x: (x[1], x[0]))]
        t["downstream_guard_lanes"] = sorted(down_guard)
        t["nb_thru_links"] = sorted(nb_thru_links)
        t["sb_thru_links"] = sorted(sb_thru_links)
        t["abd_nb_links"] = sorted(abd_nb_links)
        t["abd_sb_links"] = sorted(abd_sb_links)

    sb_len_m = round(sum(net.getEdge(eid).getLength() for eid in sb_spine), 1)
    nb_len_m = round(sum(net.getEdge(eid).getLength() for eid in nb_spine), 1)
    abd_nb_len_m = round(sum(net.getEdge(eid).getLength() for eid in abd_nb_spine), 1)
    abd_sb_len_m = round(sum(net.getEdge(eid).getLength() for eid in abd_sb_spine), 1)
    abd_nb_pure = sum(1 for eid in abd_nb_spine if eid in abd_edge_ids)
    ped_crossings = [
        e.getID() for e in net.getEdges() if e.isSpecial() and e.getFunction() == "crossing"
    ]

    # Collect edge lengths and rightmost valid bus-allowed lane IDs for both PB and ABD edges
    corridor_edge_set = pb_edge_ids | abd_edge_ids | abd_nb_set | abd_sb_set
    all_corridor_edge_lengths: dict[str, float] = {}
    corridor_bus_stop_lanes: dict[str, str] = {}
    for e in net.getEdges():
        if e.isSpecial() or e.getID() not in corridor_edge_set:
            continue
        all_corridor_edge_lengths[e.getID()] = round(e.getLength(), 1)
        for ln in e.getLanes():
            if ln.allows("bus"):
                corridor_bus_stop_lanes[e.getID()] = ln.getID()
                break

    topo = {
        "epistemic_label": "Observed (OpenStreetMap + SUMO netconvert)",
        "net_file": str(NET_FILE.relative_to(ROOT)),
        "total_net_edges": len([e for e in net.getEdges() if not e.isSpecial()]),
        "total_net_tls": len(net.getTrafficLights()),
        "corridor_pb_edge_count": len(pb_edges),
        "corridor_abd_edge_count": len(abd_edges),
        "corridor_tls_count": len(corridor_tls),
        "cross_approach_edge_count": len(cross_approach_edges),
        "cross_route_count": len(cross_routes),
        "ped_route_count": len(ped_routes),
        "pedestrian_crossing_count": len(ped_crossings),
        "sb_spine_length_m": sb_len_m,
        "nb_spine_length_m": nb_len_m,
        "abd_nb_spine_length_m": abd_nb_len_m,
        "abd_sb_spine_length_m": abd_sb_len_m,
        "abd_nb_pure_busway_edges": abd_nb_pure,
        "sb_spine_edges": sb_spine,
        "nb_spine_edges": nb_spine,
        "abd_nb_spine_edges": abd_nb_spine,
        "abd_sb_spine_edges": abd_sb_spine,
        "corridor_edge_lengths": all_corridor_edge_lengths,
        "corridor_bus_stop_lanes": corridor_bus_stop_lanes,
        "corridor_tls": corridor_tls,
        "cross_approach_edges": list(cross_approach_edges.values()),
        "cross_routes": cross_routes,
        "ped_routes": ped_routes,
        "pb_edges": pb_edges,
        "abd_edges": abd_edges,
    }
    TOPO_FILE.write_text(json.dumps(topo, indent=2, ensure_ascii=False), encoding="utf-8")
    return topo


def main() -> int:
    build_net()
    topo = extract_topology()
    print(
        f"Topology OK: {topo['total_net_edges']} edges, {topo['corridor_tls_count']} corridor signals, "
        f"{topo['cross_approach_edge_count']} cross approaches, {topo['cross_route_count']} cross routes, "
        f"{topo['ped_route_count']} ped routes"
    )
    print(f"  SB spine: {topo['sb_spine_length_m']} m ({len(topo['sb_spine_edges'])} edges)")
    print(f"  NB spine: {topo['nb_spine_length_m']} m ({len(topo['nb_spine_edges'])} edges)")
    for i, t in enumerate(topo["corridor_tls"], 1):
        print(
            f"  S{i:02d} d={t['cum_dist_m']:6.1f}m | raw_cyc={t['raw_cycle_s']:5.1f}s | "
            f"main={len(t['main_veh_links']):2d} abd={len(t['abd_bus_links']):2d} "
            f"cross={len(t['cross_veh_links']):2d} ped={len(t['ped_links']):2d} | {t['label']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
