"""
Deterministic rush-hour demand generator for Av. Pereira Barreto & Corredor ABD (Santo André, SP).

v0.2 Corredor ABD Trolleybus Edition:
  - Separates real ARTESP Corredor ABD trunk trolleybus routes (285, 286, 287, 287PIR, 287UBUS)
    onto the actual dedicated median Corredor ABD roadway (`vType="trolleybus"`, 18.5 m articulated,
    110 pax conservative peak occupancy, overhead-catenary lane-locked `lcStrategic=0`).
  - Keeps non-trunk metropolitan routes (366, 196, 151, 027EX1) on mixed Av. Pereira Barreto lanes
    (`vType="bus"`, 12.0 m, 45 pax).

Epistemic labeling:
  - Bus & trolleybus schedules (07:00-08:00 weekday departures): OBSERVED from ARTESP GTFS (2026-12-03).
  - Car and pedestrian volumes: ASSUMPTION (Pending DET e-SIC protocol 12001820269, due 2027-01-26).
"""
from __future__ import annotations

import random
import xml.etree.ElementTree as ET
from pathlib import Path

# Baseline 1-hour rush-hour demand counts (07:00-08:00).
# FIXED IDENTICALLY across EXP-00, EXP-01, EXP-02, EXP-03, EXP-04.
# Only EXP-05 scales car demand by 1.25x as an explicit oversaturation stress test.
BASE_NB_CARS = 640          # Morning peak direction (toward Centro / Santo André)
BASE_SB_CARS = 540          # Counter-peak direction (toward São Bernardo / Av. Lauro Gomes)
BASE_CROSS_CARS = 760       # Distributed across verified cross-street approaches (spillover test)
BASE_PEDESTRIANS = 240      # Pedestrians crossing Av. Pereira Barreto at signalized junctions
SIM_DEPART_WINDOW_S = 3600  # 1-hour rush hour (07:00-08:00)

# Real Corredor ABD trunk lines operated by Next Mobilidade (trolleybus / articulated BRT trunk)
ABD_TROLLEYBUS_ROUTES = {"285", "286", "287", "287PIR", "287UBUS"}

# Person-occupancy weights (standard urban mobility / Corredor ABD peak load assumptions)
CAR_OCCUPANCY = 1.3
BUS_OCCUPANCY = 45.0
TROLLEYBUS_OCCUPANCY = 110.0  # Conservative peak load (rated articulated ABD capacity: 110-154 pax)
PED_OCCUPANCY = 1.0


def _peak_weighted_departures(rng: random.Random, n: int, window_s: int = SIM_DEPART_WINDOW_S) -> list[float]:
    """
    Generate n departure times in [10, window_s - 10] with a realistic morning commuter surge:
    65% clustered in the core 30-min peak [900, 2700), 35% across the shoulders [10, 900) & [2700, 3590).
    """
    times = []
    for _ in range(n):
        if rng.random() < 0.65:
            t = rng.uniform(900.0, 2700.0)
        else:
            if rng.random() < 0.5:
                t = rng.uniform(10.0, 900.0)
            else:
                t = rng.uniform(2700.0, float(window_s - 10))
        times.append(round(t, 1))
    times.sort()
    return times


def _apply_stagger(times: list[float], fraction: float = 0.15, shift_s: float = 900.0) -> list[float]:
    """
    Shift `fraction` of peak-window [900, 2700) car departures by ±shift_s (±15 min),
    preserving the EXACT same number of trips within [10, SIM_DEPART_WINDOW_S - 10].
    """
    out = list(times)
    peak_indices = [i for i, t in enumerate(out) if 900.0 <= t < 2700.0]
    n_shift = int(round(len(times) * fraction))
    if n_shift <= 0 or not peak_indices:
        return out

    step = max(1, len(peak_indices) / n_shift)
    chosen = []
    for k in range(n_shift):
        idx = peak_indices[min(len(peak_indices) - 1, int(k * step))]
        chosen.append(idx)

    for k, idx in enumerate(chosen):
        if k % 2 == 0:
            out[idx] = round(max(10.0, out[idx] - shift_s), 1)
        else:
            out[idx] = round(min(float(SIM_DEPART_WINDOW_S - 10), out[idx] + shift_s), 1)
    out.sort()
    return out


def generate_routes_file(
    topo: dict,
    gtfs: dict,
    out_rou: Path,
    seed: int,
    demand_scale: float = 1.0,
    stagger_fraction: float = 0.0,
) -> dict:
    """
    Write deterministic SUMO routes file (.rou.xml) containing:
      - Cars on Av. Pereira Barreto NB & SB spines
      - Cars on verified cross-street approaches (measuring spillover directly)
      - Real ARTESP Corredor ABD trolleybuses (18.5 m, overhead-wire lane-locked, 110 pax) on dedicated median ABD roadway
      - Real ARTESP mixed-traffic buses (12.0 m, 45 pax) on Av. Pereira Barreto
      - Pedestrians walking across Av. Pereira Barreto at signalized crossings
    """
    rng = random.Random(seed)
    root = ET.Element("routes")

    # Vehicle types
    ET.SubElement(
        root, "vType", id="car", vClass="passenger",
        accel="2.4", decel="4.5", sigma="0.45", length="4.5",
        minGap="2.2", maxSpeed="13.89", color="13,122,111",
    )
    ET.SubElement(
        root, "vType", id="cross_car", vClass="passenger",
        accel="2.4", decel="4.5", sigma="0.45", length="4.5",
        minGap="2.2", maxSpeed="11.11", color="100,116,139",
    )
    ET.SubElement(
        root, "vType", id="bus", vClass="bus",
        accel="1.2", decel="3.5", sigma="0.30", length="12.0",
        minGap="3.0", maxSpeed="13.89", color="51,65,85",
    )
    # Articulated electric trolleybus: 18.5m, smooth electric accel/decel, wire-locked (no overtaking/weaving)
    ET.SubElement(
        root, "vType", id="trolleybus", vClass="bus",
        accel="1.05", decel="3.0", sigma="0.25", length="18.5",
        minGap="3.5", tau="1.2", maxSpeed="13.89",
        lcStrategic="1.0", lcCooperative="0.5", lcSpeedGain="0.0", lcKeepRight="0.0",
        color="24,28,34",
    )

    sb_edges = topo["sb_spine_edges"]
    nb_edges = topo["nb_spine_edges"]
    abd_nb_edges = topo.get("abd_nb_spine_edges") or nb_edges
    abd_sb_edges = topo.get("abd_sb_spine_edges") or sb_edges

    ET.SubElement(root, "route", id="r_pb_sb", edges=" ".join(sb_edges))
    ET.SubElement(root, "route", id="r_pb_nb", edges=" ".join(nb_edges))
    ET.SubElement(root, "route", id="r_abd_nb", edges=" ".join(abd_nb_edges))
    ET.SubElement(root, "route", id="r_abd_sb", edges=" ".join(abd_sb_edges))

    edge_len = topo.get("corridor_edge_lengths") or {e["id"]: e["length_m"] for e in topo["pb_edges"]}
    bus_stop_lanes = topo.get("corridor_bus_stop_lanes") or {}

    def stop_edges_for(spine: list[str], min_len: float = 55.0) -> list[str]:
        long_edges = [
            (idx, eid) for idx, eid in enumerate(spine)
            if edge_len.get(eid, 0.0) >= min_len and 1 <= idx <= len(spine) - 2
        ]
        if len(long_edges) < 4:
            return [eid for _, eid in long_edges]
        picks = [long_edges[int(len(long_edges) * f)][1] for f in (0.15, 0.40, 0.65, 0.88)]
        return list(dict.fromkeys(picks))

    sb_stops = stop_edges_for(sb_edges, 85.0)
    nb_stops = stop_edges_for(nb_edges, 85.0)
    abd_nb_stops = stop_edges_for(abd_nb_edges, 60.0)
    abd_sb_stops = stop_edges_for(abd_sb_edges, 85.0)

    cross_routes = topo["cross_routes"]
    for cr in cross_routes:
        ET.SubElement(root, "route", id=cr["id"], edges=" ".join(cr["edges"]))

    n_nb = int(round(BASE_NB_CARS * demand_scale))
    n_sb = int(round(BASE_SB_CARS * demand_scale))
    n_cross = int(round(BASE_CROSS_CARS * demand_scale))

    nb_times = _peak_weighted_departures(rng, n_nb)
    sb_times = _peak_weighted_departures(rng, n_sb)
    cross_times = _peak_weighted_departures(rng, n_cross)

    if stagger_fraction > 0.0:
        nb_times = _apply_stagger(nb_times, fraction=stagger_fraction)
        sb_times = _apply_stagger(sb_times, fraction=stagger_fraction)

    # Real ARTESP GTFS weekday buses departing between 07:00 and 08:00
    gtfs_hour_buses = [
        b for b in gtfs["weekday_peak_departures"]
        if 0 <= b["dep_offset_sec_from_0700"] < SIM_DEPART_WINDOW_S
    ]

    events: list[tuple[float, str, ET.Element]] = []

    for i, t in enumerate(nb_times):
        v = ET.Element(
            "vehicle", id=f"car_nb_{i:04d}", type="car", route="r_pb_nb",
            depart=f"{t:.1f}", departLane="best", departSpeed="max",
        )
        events.append((t, v.attrib["id"], v))

    for i, t in enumerate(sb_times):
        v = ET.Element(
            "vehicle", id=f"car_sb_{i:04d}", type="car", route="r_pb_sb",
            depart=f"{t:.1f}", departLane="best", departSpeed="max",
        )
        events.append((t, v.attrib["id"], v))

    for i, t in enumerate(cross_times):
        cr = cross_routes[i % len(cross_routes)]
        v = ET.Element(
            "vehicle", id=f"cross_{i:04d}", type="cross_car", route=cr["id"],
            depart=f"{t:.1f}", departLane="best", departSpeed="max",
        )
        events.append((t, v.attrib["id"], v))

    n_trolleys = 0
    n_mixed_buses = 0
    for i, b in enumerate(gtfs_hour_buses):
        t = round(max(10.0, float(b["dep_offset_sec_from_0700"])), 1)
        is_nb = b["direction"] == "NB"
        rshort = b["route_short_name"]
        is_trolley = rshort in ABD_TROLLEYBUS_ROUTES

        if is_trolley:
            n_trolleys += 1
            vtype = "trolleybus"
            vid = f"trolley_{b['direction'].lower()}_{rshort}_{i:03d}"
            route_id = "r_abd_nb" if is_nb else "r_abd_sb"
            stop_edges = abd_nb_stops if is_nb else abd_sb_stops
            dwell_s = "22.0"  # Higher passenger boarding dwell for 110-154 pax articulated trolleybus
        else:
            n_mixed_buses += 1
            vtype = "bus"
            vid = f"bus_{b['direction'].lower()}_{rshort}_{i:03d}"
            route_id = "r_pb_nb" if is_nb else "r_pb_sb"
            stop_edges = nb_stops if is_nb else sb_stops
            dwell_s = "18.0"

        v = ET.Element(
            "vehicle",
            id=vid,
            type=vtype,
            route=route_id,
            depart=f"{t:.1f}",
            departLane="best",
            departSpeed="max",
        )
        for se in stop_edges:
            stop_lane = bus_stop_lanes.get(se, f"{se}_0")
            ET.SubElement(v, "stop", lane=stop_lane, endPos="-22.0", duration=dwell_s, friendlyPos="true")
        events.append((t, vid, v))

    ped_routes = topo["ped_routes"]
    ped_times = _peak_weighted_departures(rng, BASE_PEDESTRIANS)
    n_peds_written = 0
    if ped_routes:
        for i, t in enumerate(ped_times):
            pr = ped_routes[i % len(ped_routes)]
            p = ET.Element("person", id=f"ped_{i:04d}", depart=f"{t:.1f}")
            ET.SubElement(p, "walk", **{"from": pr["from_edge"], "to": pr["to_edge"]})
            events.append((t, p.attrib["id"], p))
            n_peds_written += 1

    events.sort(key=lambda x: (x[0], x[1]))
    for _, _, elem in events:
        root.append(elem)

    out_rou.parent.mkdir(parents=True, exist_ok=True)
    ET.indent(root, space="  ")
    ET.ElementTree(root).write(out_rou, encoding="utf-8", xml_declaration=True)

    return {
        "seed": seed,
        "demand_scale": demand_scale,
        "stagger_fraction": stagger_fraction,
        "car_nb_trips": n_nb,
        "car_sb_trips": n_sb,
        "car_cross_trips": n_cross,
        "car_total_trips": n_nb + n_sb + n_cross,
        "trolleybus_trips": n_trolleys,
        "mixed_bus_trips": n_mixed_buses,
        "bus_trips": n_trolleys + n_mixed_buses,
        "ped_trips": n_peds_written,
        "total_trips": n_nb + n_sb + n_cross + n_trolleys + n_mixed_buses + n_peds_written,
    }
