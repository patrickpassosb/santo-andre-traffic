#!/usr/bin/env python3
"""
Convert data/raw/pereira_barreto.osm into a clean Eclipse SUMO network (net/pereira_barreto.net.xml)
and export data/processed/corridor_topology.json with:
  - Continuous NB and SB spines along Av. Pereira Barreto + 100% pure NB Corredor ABD busway spine
  - Exact per-TLS foe matrices (from SUMO junction request foes + shared output lanes)
  - Exact per-link internal junction clearance distances (`via_lengths_m`) for physical all-red timing
  - Exact per-link pedestrian crossing lengths (`crossing_lengths_m`) for CONTRAN Vol. V clearance
  - Real GTFS Corredor ABD station & Av. Pereira Barreto stop coordinates snapped to exact lanes
  - Verified cross-street routes across the 7 signalized cross-street junctions without untagged median nodes
  - Direct corridor-to-cross-street turning routes exiting straight off Av. Pereira Barreto
  - Verified pedestrian crossing routes across all 8 pedestrian-signalized intersections (S01, S03..S09)
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections import deque
from pathlib import Path

import sumolib
import traci

ROOT = Path(__file__).resolve().parent.parent
OSM_FILE = ROOT / "data" / "raw" / "pereira_barreto.osm"
NET_FILE = ROOT / "net" / "pereira_barreto.net.xml"
TOPO_FILE = ROOT / "data" / "processed" / "corridor_topology.json"
GTFS_FILE = ROOT / "data" / "processed" / "artesp_corridor_buses.json"


def haversine_m(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def build_net(force: bool = False) -> None:
    if not OSM_FILE.exists():
        raise FileNotFoundError(f"Missing {OSM_FILE}; run scripts/fetch_real_data.py first.")
    if NET_FILE.exists() and NET_FILE.stat().st_size > 1_000_000 and not force:
        print(f"Using existing {NET_FILE} ({NET_FILE.stat().st_size:,} bytes)")
        return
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

    def lonlat_to_xy(lon: float, lat: float) -> tuple[float, float]:
        x = c_min_x + (lon - o_min_x) / (o_max_x - o_min_x) * (c_max_x - c_min_x)
        y = c_min_y + (lat - o_min_y) / (o_max_y - o_min_y) * (c_max_y - c_min_y)
        return x, y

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

    def pure_abd_bfs(start_id: str, end_id: str) -> list[str]:
        if start_id not in abd_edge_ids or end_id not in abd_edge_ids:
            return []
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

    # NB: Av. Lauro Gomes (286526565#1) -> Av. Ramiro Colleoni (730913826#1) 100% on pure Corredor ABD median
    abd_nb_spine = pure_abd_bfs("286526565#1", "730913826#1")
    # SB: OSM currently maps the central Corredor ABD median as one-way NB north of Rua Caminho do Pilar;
    # SB trunk buses run on the parallel Av. Pereira Barreto SB spine (disclosed transparently).
    abd_sb_spine = list(sb_spine)

    corridor_tls = []
    cross_approach_edges: dict[str, dict] = {}
    cross_routes: list[dict] = []
    turn_routes: list[dict] = []
    ped_routes: list[dict] = []

    # Helper: reject ONLY passenger routes crossing an UNSIGNALIZED median cut-through node where
    # a cross-street edge (not PB/ABD) intersects an ABD busway edge (6814331717, 6814331729, 1389045578).
    unsig_abd_nodes = {
        n.getID()
        for n in net.getNodes()
        if n.getType() != "traffic_light"
        and any(e.getID() in abd_edge_ids for e in n.getIncoming())
        and any(e.getID() not in abd_edge_ids and e.getID() not in pb_edge_ids for e in n.getIncoming() if not e.isSpecial())
    }

    def crosses_unsig_abd(path_edges: list) -> bool:
        for pe in path_edges[:-1]:
            if pe.getToNode().getID() in unsig_abd_nodes:
                return True
        return False

    for tls in net.getTrafficLights():
        tls_id = tls.getID()
        conns = tls.getConnections()
        in_edges = {c[0].getEdge() for c in conns if not c[0].getEdge().isSpecial()}
        if not any(e.getID() in spine_set for e in in_edges):
            continue

        nodes = {c[0].getEdge().getToNode() for c in conns if not c[0].getEdge().isSpecial()}
        xs = [n.getCoord()[0] for n in nodes]
        ys = [n.getCoord()[1] for n in nodes]
        cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
        lon, lat = xy_to_lonlat(cx, cy)

        main_veh_links, abd_bus_links, cross_veh_links, ped_links = set(), set(), set(), set()
        cross_names = set()
        in_cross_objs, out_cross_objs, out_main_objs = set(), set(), set()
        crossing_lengths: dict[str, float] = {}
        via_lengths: dict[str, float] = {}
        by_tl_node_idx: dict[int, list[tuple[object, int]]] = {}
        out_lanes_by_tl: dict[int, set[str]] = {}

        for in_lane, out_lane, link_idx in conns:
            ie = in_lane.getEdge()
            oe = out_lane.getEdge()
            node = ie.getToNode()
            out_lanes_by_tl.setdefault(link_idx, set()).add(out_lane.getID())
            for nc in node.getConnections():
                if nc.getFromLane().getID() == in_lane.getID() and nc.getToLane().getID() == out_lane.getID():
                    by_tl_node_idx.setdefault(link_idx, []).append((node, nc.getJunctionIndex()))
                    if not ie.isSpecial() and not oe.isSpecial():
                        # Measure exact internal junction traversal distance along internal via-lanes
                        vl = nc.getViaLaneID()
                        total_v = 0.0
                        seen_vl = set()
                        while vl and vl not in seen_vl and net.hasEdge(vl.rsplit("_", 1)[0]):
                            seen_vl.add(vl)
                            lo = net.getLane(vl)
                            total_v += lo.getLength()
                            nxt_v = next(
                                (
                                    oc.getToLane().getID()
                                    for oc in lo.getOutgoing()
                                    if oc.getToLane().getEdge().getFunction() == "internal"
                                ),
                                "",
                            )
                            vl = nxt_v
                        if total_v > 0.0:
                            k_str = str(link_idx)
                            via_lengths[k_str] = max(via_lengths.get(k_str, 0.0), round(total_v, 1))

            if ie.isSpecial() or oe.isSpecial() or ie.getFunction() == "crossing" or oe.getFunction() == "crossing":
                ped_links.add(link_idx)
                if oe.getFunction() == "crossing":
                    crossing_lengths[str(link_idx)] = round(oe.getLength(), 1)
                continue

            if ie.getID() in pb_edge_ids:
                main_veh_links.add(link_idx)
                if oe.allows("passenger") and oe.getID() in pb_edge_ids:
                    out_main_objs.add(oe)
                elif oe.allows("passenger") and oe.getID() not in abd_edge_ids:
                    out_cross_objs.add(oe)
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

        progs = tls.getPrograms()
        prog0 = next(iter(progs.values())) if progs else None
        phases = [{"duration": round(ph.duration, 1), "state": ph.state} for ph in prog0.getPhases()] if prog0 else []
        n_links = len(phases[0]["state"]) if phases else 0

        # Exact foe pairs from SUMO junction foe matrix + shared output lane check (fixes C4!)
        foe_pairs: list[list[int]] = []
        for a in range(n_links):
            for b in range(a + 1, n_links):
                conflict = bool(out_lanes_by_tl.get(a, set()) & out_lanes_by_tl.get(b, set()))
                if not conflict:
                    for na, ia in by_tl_node_idx.get(a, []):
                        for nb, ib in by_tl_node_idx.get(b, []):
                            if na.getID() == nb.getID() and ia >= 0 and ib >= 0 and na.areFoes(ia, ib):
                                conflict = True
                                break
                        if conflict:
                            break
                if conflict:
                    foe_pairs.append([a, b])

        # Build verified cross-street routes at ALL signalized cross-streets (including S01 & S08!)
        # Allow short internal median connectors inside joined junctions, requiring only safe start/end edges >= 12m.
        seen_pairs = set()
        tls_cross_added = 0
        for ie in sorted(in_cross_objs, key=lambda x: x.getID()):
            upstreams = [
                u for u in ie.getIncoming()
                if not u.isSpecial() and u.allows("passenger")
                and u.getID() not in pb_edge_ids and u.getID() not in abd_edge_ids
                and u.getID() != ie.getID() and u.getLength() >= 15.0
            ]
            start_e = upstreams[0] if upstreams else ie
            if start_e.getLength() < 12.0:
                # Try one edge further upstream (handles 0.2m cluster stub entries like S08 Caminho do Pilar)
                up2 = [
                    u for u in start_e.getIncoming()
                    if not u.isSpecial() and u.allows("passenger")
                    and u.getID() not in pb_edge_ids and u.getID() not in abd_edge_ids
                    and u.getLength() >= 12.0
                ]
                if not up2:
                    continue
                start_e = up2[0]
            if start_e.getID() not in cross_approach_edges:
                cross_approach_edges[start_e.getID()] = {
                    "id": start_e.getID(),
                    "name": (start_e.getName() or start_e.getID()).strip(),
                    "tls_id": tls_id,
                    "length_m": round(start_e.getLength(), 1),
                    "lanes": start_e.getLaneNumber(),
                }

            targets = sorted(out_cross_objs, key=lambda x: x.getID()) + sorted(out_main_objs, key=lambda x: x.getID())
            for oe in targets:
                # Pick a clean exit edge >= 12m (walk 1 edge downstream if oe is a short median connector)
                cand_outs = [oe] if oe.getLength() >= 12.0 else [
                    d for d in oe.getOutgoing()
                    if not d.isSpecial() and d.allows("passenger") and d.getLength() >= 12.0
                    and d.getID() not in abd_edge_ids
                ][:2]
                for target_e in cand_outs:
                    if (start_e.getID(), target_e.getID()) in seen_pairs or start_e.getID() == target_e.getID():
                        continue
                    if start_e.getID().lstrip("-") == target_e.getID().lstrip("-"):
                        continue
                    path, _ = net.getShortestPath(start_e, target_e, vClass="passenger")
                    if path and ie in path and 2 <= len(path) <= 7:
                        eids = [pe.getID() for pe in path]
                        if (
                            len(eids) == len(set(eids))
                            and not any(eid in abd_edge_ids for eid in eids)
                            and not crosses_unsig_abd(path)
                        ):
                            seen_pairs.add((start_e.getID(), target_e.getID()))
                            cross_routes.append(
                                {
                                    "id": f"cross_{len(cross_routes):03d}",
                                    "tls_id": tls_id,
                                    "street": (ie.getName() or ie.getID()).strip(),
                                    "kind": "cross_through" if target_e.getID() not in pb_edge_ids else "cross_to_main",
                                    "edges": eids,
                                }
                            )
                            tls_cross_added += 1
                            break
                if tls_cross_added >= 4:
                    break
            if tls_cross_added >= 4:
                break

        # Collect candidate pedestrian crossing pairs for ALL pedestrian-signalized intersections
        # (filtered below via live SUMO TraCI traversal to keep ONLY pure-signalized routes:
        # >=1 crossing of this exact TLS, 0 unsignalized crossings, 0 other-signal crossings — fixes M2!).
        if ped_links:
            crossings = set()
            for il, ol, idx in conns:
                if idx in ped_links and ol.getEdge().getFunction() == "crossing":
                    crossings.add(ol.getEdge())

            def nearby_ped_sidewalks(start_was: list, max_hops: int = 4) -> list:
                found_e: list[tuple[int, object]] = []
                q_p = deque([(wa, 0) for wa in start_was])
                seen_p = {wa.getID() for wa in start_was}
                while q_p:
                    cur_e, hops = q_p.popleft()
                    if hops > max_hops:
                        continue
                    nbrs = list(cur_e.getIncoming().keys()) + list(cur_e.getOutgoing().keys())
                    if not cur_e.isSpecial():
                        for nd in (cur_e.getFromNode(), cur_e.getToNode()):
                            nbrs.extend(nd.getIncoming())
                            nbrs.extend(nd.getOutgoing())
                    for nb in nbrs:
                        nid = nb.getID()
                        if nid in seen_p:
                            continue
                        seen_p.add(nid)
                        if not nb.isSpecial() and nb.allows("pedestrian"):
                            if nb.getLength() >= 6.0:
                                found_e.append((hops, nb))
                            else:
                                q_p.append((nb, hops + 1))
                        elif nb.getFunction() == "walkingarea":
                            q_p.append((nb, hops + 1))
                found_e.sort(key=lambda x: (x[0], -x[1].getLength(), x[1].getID()))
                return [e_obj for _, e_obj in found_e]

            seen_ped = set()
            for ce in sorted(crossings, key=lambda x: x.getID()):
                from_norm = nearby_ped_sidewalks(list(ce.getIncoming().keys()))
                to_norm = nearby_ped_sidewalks(list(ce.getOutgoing().keys()))
                for fe in from_norm[:6]:
                    for te in to_norm[:6]:
                        if fe.getID() == te.getID():
                            continue
                        for a, b in ((fe.getID(), te.getID()), (te.getID(), fe.getID())):
                            pair = (tls_id, a, b)
                            if pair in seen_ped:
                                continue
                            seen_ped.add(pair)
                            ped_routes.append(
                                {
                                    "tls_id": tls_id,
                                    "crossing_edge": ce.getID(),
                                    "from_edge": a,
                                    "to_edge": b,
                                }
                            )

        # Map internal short-block feeder links inside joined TLS clusters: if link `a` exits onto
        # an edge (<40m) that is itself an incoming approach of another link `b` in this SAME TLS,
        # never extend `a` into an overlap stage while all of its downstream links `b` are red
        # (prevents queueing vehicles on top of internal crosswalks like S08 :6814331741_c0!).
        in_edge_links: dict[str, set[int]] = {}
        out_edge_by_link: dict[int, set[str]] = {}
        for in_lane, out_lane, link_idx in conns:
            ie, oe = in_lane.getEdge(), out_lane.getEdge()
            if ie.isSpecial() or oe.isSpecial():
                continue
            in_edge_links.setdefault(ie.getID(), set()).add(link_idx)
            if oe.getLength() < 40.0:
                out_edge_by_link.setdefault(link_idx, set()).add(oe.getID())
        internal_feeders: dict[str, list[int]] = {}
        for lk, oedges in out_edge_by_link.items():
            downs = sorted({dl for oe_id in oedges for dl in in_edge_links.get(oe_id, set()) if dl != lk})
            if downs:
                internal_feeders[str(lk)] = downs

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
                "crossing_lengths_m": crossing_lengths,
                "via_lengths_m": via_lengths,
                "internal_feeders": internal_feeders,
                "foe_pairs": foe_pairs,
                "num_links": n_links,
                "raw_cycle_s": round(sum(p["duration"] for p in phases), 1),
                "default_phases": phases,
                "is_active_signal": n_links > 2 and (bool(foe_pairs) or bool(cross_veh_links) or bool(ped_links)),
            }
        )

    # Sort North -> South along Av. Pereira Barreto
    corridor_tls.sort(key=lambda x: -x["lat"])

    # Live SUMO TraCI verification of pedestrian routes (fixes M2!): keep ONLY routes that
    # traverse >= 1 signalized crossing of their claimed TLS and ZERO unsignalized or other-TLS crossings.
    sig_crossings_by_tls: dict[str, set[str]] = {}
    for t in corridor_tls:
        tls_obj = net.getTLSSecure(t["tls_id"])
        sig_crossings_by_tls[t["tls_id"]] = {
            ol.getEdge().getID()
            for il, ol, li in tls_obj.getConnections()
            if li in t["ped_links"] and ol.getEdge().getFunction() == "crossing"
        }
    all_crossings_set = {e.getID() for e in net.getEdges() if e.isSpecial() and e.getFunction() == "crossing"}

    traci.start([
        "sumo", "--net-file", str(NET_FILE), "--begin", "0", "--end", "10",
        "--no-step-log", "true", "--no-warnings", "true",
    ])
    routable_peds: list[dict] = []
    try:
        for cand in ped_routes:
            st = traci.simulation.findIntermodalRoute(
                cand["from_edge"], cand["to_edge"], modes="", pType="DEFAULT_PEDTYPE"
            )
            if st and any(s.edges for s in st) and len(st[0].edges) <= 8:
                routable_peds.append(cand)
    finally:
        traci.close()

    with tempfile.NamedTemporaryFile(suffix=".rou.xml", delete=False) as tf:
        tmp_rou = Path(tf.name)
    try:
        r_xml = ET.Element("routes")
        for ci, cand in enumerate(routable_peds):
            p_el = ET.SubElement(r_xml, "person", id=f"chk_{ci:04d}", depart="0.0")
            ET.SubElement(p_el, "walk", **{"from": cand["from_edge"], "to": cand["to_edge"]})
        ET.ElementTree(r_xml).write(tmp_rou, encoding="utf-8", xml_declaration=True)

        traci.start([
            "sumo", "--net-file", str(NET_FILE), "--route-files", str(tmp_rou),
            "--begin", "0", "--end", "450", "--no-step-log", "true", "--no-warnings", "true",
        ])
        traversed: dict[int, set[str]] = {ci: set() for ci in range(len(routable_peds))}
        try:
            for _ in range(420):
                traci.simulationStep()
                pids = traci.person.getIDList()
                if not pids:
                    break
                for pid in pids:
                    eid = traci.person.getRoadID(pid)
                    if eid in all_crossings_set:
                        traversed[int(pid.split("_")[1])].add(eid)
        finally:
            traci.close()
    finally:
        tmp_rou.unlink(missing_ok=True)

    # Select up to 2 clean routes per pedestrian-signalized TLS (preferring reversible pairs with fewest crossings)
    pure_by_tls: dict[str, list[dict]] = {}
    for ci, cand in enumerate(routable_peds):
        tid = cand["tls_id"]
        xs = traversed[ci]
        own = sig_crossings_by_tls.get(tid, set())
        if (xs & own) and not (xs - own):
            entry = dict(cand)
            entry["verified_crossings"] = sorted(xs)
            entry["crossing_edge"] = sorted(xs)[0]
            pure_by_tls.setdefault(tid, []).append(entry)

    verified_ped_routes: list[dict] = []
    for t in corridor_tls:
        tid = t["tls_id"]
        hits = pure_by_tls.get(tid, [])
        if not hits:
            continue
        hits.sort(key=lambda r: (len(r["verified_crossings"]), r["from_edge"], r["to_edge"]))
        by_pair = {(r["from_edge"], r["to_edge"]): r for r in hits}
        picked: list[dict] = []
        for r in hits:
            rev = by_pair.get((r["to_edge"], r["from_edge"]))
            if rev is not None:
                picked = [r, rev]
                break
        if not picked:
            picked = [hits[0]]
        for r in picked:
            verified_ped_routes.append(
                {
                    "id": f"ped_{len(verified_ped_routes):03d}",
                    "tls_id": tid,
                    "crossing_edge": r["crossing_edge"],
                    "verified_crossings": r["verified_crossings"],
                    "from_edge": r["from_edge"],
                    "to_edge": r["to_edge"],
                }
            )
    ped_routes = verified_ped_routes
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

    # Build direct corridor-to-cross-street turning routes exiting straight off Av. Pereira Barreto
    # (strictly follows the NB/SB spine up to the junction, then exits directly onto a side street —
    # never looping through back streets or short cross-street pockets like 154416243!).
    nb_spine_idx = {eid: i for i, eid in enumerate(nb_spine)}
    sb_spine_idx = {eid: i for i, eid in enumerate(sb_spine)}
    for t in corridor_tls:
        if not t["is_active_signal"]:
            continue
        tls = net.getTLSSecure(t["tls_id"])
        for direction, sp_list, sp_map in (
            ("NB", nb_spine, nb_spine_idx),
            ("SB", sb_spine, sb_spine_idx),
        ):
            added_dir = False
            for il, ol, _ in sorted(
                tls.getConnections(),
                key=lambda c: (c[0].getEdge().getID(), c[1].getEdge().getID()),
            ):
                ie, oe = il.getEdge(), ol.getEdge()
                if ie.getID() not in sp_map or sp_map[ie.getID()] < 2:
                    continue
                if oe.isSpecial() or not oe.allows("passenger"):
                    continue
                if oe.getID() in pb_edge_ids or oe.getID() in abd_edge_ids:
                    continue
                # Walk 1 downstream edge if oe is a short connector stub (<15m)
                tail_edges = [oe]
                if oe.getLength() < 15.0:
                    outs = sorted(
                        [
                            x
                            for x in oe.getOutgoing()
                            if not x.isSpecial()
                            and x.allows("passenger")
                            and x.getID() not in pb_edge_ids
                            and x.getID() not in abd_edge_ids
                            and x.getLength() >= 15.0
                        ],
                        key=lambda x: -x.getLength(),
                    )
                    if not outs:
                        continue
                    tail_edges.append(outs[0])
                prefix = sp_list[: sp_map[ie.getID()] + 1]
                full_eids = prefix + [x.getID() for x in tail_edges]
                if len(full_eids) != len(set(full_eids)):
                    continue
                if any(eid in abd_edge_ids for eid in full_eids):
                    continue
                full_objs = [net.getEdge(eid) for eid in full_eids]
                if crosses_unsig_abd(full_objs):
                    continue
                pb_in_path = sum(net.getEdge(eid).getLength() for eid in prefix if eid in pb_edge_ids)
                if pb_in_path < 200.0:
                    continue
                exit_e = tail_edges[-1]
                turn_routes.append(
                    {
                        "id": f"turn_{direction.lower()}_{len(turn_routes):03d}",
                        "direction": direction,
                        "tls_id": t["tls_id"],
                        "exit_street": (exit_e.getName() or exit_e.getID()).strip(),
                        "edges": full_eids,
                    }
                )
                added_dir = True
                break
            if added_dir:
                continue

    # Spine neighbor helper for 160m multi-edge detection & 120m spillover guard
    nb_set, sb_set = set(nb_spine), set(sb_spine)
    abd_nb_set, abd_sb_set = set(abd_nb_spine), set(abd_sb_spine)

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

    # Snap real GTFS Corredor ABD stations and Av. Pereira Barreto roadside stops directly to SUMO lanes (fixes S5!)
    def snap_stops_to_spine(stops_list: list[dict], spine_edges: list[str], max_snap_m: float = 40.0) -> list[dict]:
        snapped = []
        used_names = set()
        used_edges = set()
        for st in stops_list:
            nm = st["stop_name"].strip()
            if nm in used_names:
                continue
            px, py = lonlat_to_xy(st["lon"], st["lat"])
            best = None
            for idx, eid in enumerate(spine_edges):
                if idx == 0 or idx == len(spine_edges) - 1:
                    continue
                e = net.getEdge(eid)
                if e.getLength() < 48.0:
                    continue
                bus_lane = next((ln for ln in e.getLanes() if ln.allows("bus")), None)
                if not bus_lane:
                    continue
                shape = bus_lane.getShape()
                cum = 0.0
                for k in range(len(shape) - 1):
                    x1, y1 = shape[k]
                    x2, y2 = shape[k + 1]
                    dx, dy = x2 - x1, y2 - y1
                    seg2 = dx * dx + dy * dy
                    frac = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / seg2)) if seg2 > 0 else 0.0
                    cx_p, cy_p = x1 + frac * dx, y1 + frac * dy
                    d = math.hypot(px - cx_p, py - cy_p)
                    pos = cum + frac * math.sqrt(seg2)
                    if best is None or d < best[0]:
                        # Keep >= 62m bay pocket on long blocks (>=80m) so even 2-3 back-to-back 18.5m
                        # articulated buses never overhang upstream junctions (fixes S03 rear-bumper clip!)
                        min_front = 62.0 if e.getLength() >= 80.0 else 34.0
                        clamped = max(min_front, min(e.getLength() - 12.0, pos))
                        best = (d, idx, eid, bus_lane.getID(), round(clamped, 1), round(e.getLength(), 1))
                    cum += math.sqrt(seg2)
            if best and best[0] <= max_snap_m and best[2] not in used_edges:
                used_names.add(nm)
                used_edges.add(best[2])
                snapped.append(
                    {
                        "name": nm,
                        "spine_index": best[1],
                        "edge_id": best[2],
                        "lane_id": best[3],
                        "end_pos_m": best[4],
                        "edge_length_m": best[5],
                        "snap_dist_m": round(best[0], 1),
                    }
                )
        snapped.sort(key=lambda x: x["spine_index"])
        return snapped

    gtfs_stops_snapped = {"abd_nb": [], "abd_sb": [], "mixed_nb": [], "mixed_sb": []}
    if GTFS_FILE.exists():
        gtfs_data = json.loads(GTFS_FILE.read_text(encoding="utf-8"))
        abd_gtfs = [s for s in gtfs_data.get("stops", []) if s.get("is_abd_station")]
        mix_gtfs = [s for s in gtfs_data.get("stops", []) if not s.get("is_abd_station")]
        gtfs_stops_snapped["abd_nb"] = snap_stops_to_spine(abd_gtfs, abd_nb_spine, max_snap_m=40.0)
        gtfs_stops_snapped["abd_sb"] = snap_stops_to_spine(abd_gtfs, abd_sb_spine, max_snap_m=40.0)
        # Keep up to 4 well-spaced real roadside stops along Av. Pereira Barreto for route 196
        m_nb = snap_stops_to_spine(mix_gtfs, nb_spine, max_snap_m=35.0)
        m_sb = snap_stops_to_spine(mix_gtfs, sb_spine, max_snap_m=35.0)
        gtfs_stops_snapped["mixed_nb"] = m_nb[::max(1, len(m_nb) // 4)][:4] if len(m_nb) > 4 else m_nb
        gtfs_stops_snapped["mixed_sb"] = m_sb[::max(1, len(m_sb) // 4)][:4] if len(m_sb) > 4 else m_sb

    sb_len_m = round(sum(net.getEdge(eid).getLength() for eid in sb_spine), 1)
    nb_len_m = round(sum(net.getEdge(eid).getLength() for eid in nb_spine), 1)
    abd_nb_len_m = round(sum(net.getEdge(eid).getLength() for eid in abd_nb_spine), 1)
    abd_sb_len_m = round(sum(net.getEdge(eid).getLength() for eid in abd_sb_spine), 1)
    abd_nb_pure = sum(1 for eid in abd_nb_spine if eid in abd_edge_ids)
    ped_crossings = [e.getID() for e in net.getEdges() if e.isSpecial() and e.getFunction() == "crossing"]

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
        "active_signal_count": sum(1 for t in corridor_tls if t["is_active_signal"]),
        "cross_approach_edge_count": len(cross_approach_edges),
        "cross_route_count": len(cross_routes),
        "turn_route_count": len(turn_routes),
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
        "gtfs_stops_snapped": gtfs_stops_snapped,
        "corridor_edge_lengths": all_corridor_edge_lengths,
        "corridor_bus_stop_lanes": corridor_bus_stop_lanes,
        "corridor_tls": corridor_tls,
        "cross_approach_edges": list(cross_approach_edges.values()),
        "cross_routes": cross_routes,
        "turn_routes": turn_routes,
        "ped_routes": ped_routes,
        "pb_edges": pb_edges,
        "abd_edges": abd_edges,
    }
    TOPO_FILE.write_text(json.dumps(topo, indent=2, ensure_ascii=False), encoding="utf-8")
    return topo


def main() -> int:
    force = "--force-netconvert" in sys.argv
    build_net(force=force)
    topo = extract_topology()
    print(
        f"Topology OK: {topo['total_net_edges']} edges, {topo['active_signal_count']}/{topo['corridor_tls_count']} active signals, "
        f"{topo['cross_route_count']} cross routes, {topo['turn_route_count']} turn routes, {topo['ped_route_count']} ped routes"
    )
    print(f"  Snapped real GTFS stops: ABD_NB={len(topo['gtfs_stops_snapped']['abd_nb'])}, ABD_SB={len(topo['gtfs_stops_snapped']['abd_sb'])}, MIX_NB={len(topo['gtfs_stops_snapped']['mixed_nb'])}, MIX_SB={len(topo['gtfs_stops_snapped']['mixed_sb'])}")
    by_tls = {}
    for cr in topo["cross_routes"]:
        by_tls[cr["tls_id"]] = by_tls.get(cr["tls_id"], 0) + 1
    for i, t in enumerate(topo["corridor_tls"], 1):
        print(
            f"  S{i:02d} active={str(t['is_active_signal']):5s} d={t['cum_dist_m']:6.1f}m | "
            f"links={t['num_links']:2d} foes={len(t['foe_pairs']):3d} cross_rts={by_tls.get(t['tls_id'], 0):2d} | {t['label']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
