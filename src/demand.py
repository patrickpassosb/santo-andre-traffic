"""
Deterministic rush-hour demand generator for Av. Pereira Barreto & Corredor ABD (Santo André, SP).

v0.4 Rigor Edition (fixes Opus 5.5 N1, N6, N7):
  - Adds a 15-minute warm-up period [0, 900s) before the 1-hour measurement window [900, 4500s)
    so the network does not start unrealistically empty.
  - Uses ONLY strict Av. Pereira Barreto / Corredor ABD ARTESP GTFS routes (6 routes:
    5 Corredor ABD trunk lines 285/286/287/287PIR/287UBUS + 1 mixed avenue line 196).
  - Places stops at real GPS-snapped GTFS station coordinates (Parada Metropolitana Pilar,
    Estela, Gilda, Paraíso + real Av. Pereira Barreto roadside stops) with stochastic dwell.
  - Adds direct corridor-to-cross-street turning movements (~16.7%, 1 in 6 corridor cars exiting
    directly off Av. Pereira Barreto onto side streets) and distributes cross-street demand evenly
    across the 7 signalized cross-street junctions without untagged OSM median nodes (S01, S02,
    S03, S05, S06, S07, S09; S04 is a mid-block ped crossing and S08 has untagged median nodes).
  - Distributes crossing pedestrians evenly across all 8 pedestrian-signalized intersections
    (S01, S03, S04, S05, S06, S07, S08, S09; S02 has no pedestrian crossings in OSM).
  - Uses an isolated RNG (`seed + 10_000`) for peak-out staggering (Common Random Numbers) so
    staggered and unstaggered runs under the same seed share identical bus dwell times and
    pedestrian departure times. Staggering shifts 15% of ALL corridor cars (~23% of core-peak
    corridor departures; cross-street cars untouched) into the morning shoulders while conserving
    exact hourly trip counts.

Epistemic labeling:
  - Bus schedules (07:00-08:00 weekday departures) & station coordinates: OBSERVED (ARTESP GTFS 2026-12-03).
  - Corredor ABD vehicle propulsion (trolleybus/articulated BRT), occupancy weights, car & pedestrian
    volumes: UNCALIBRATED ASSUMPTION (Pending DET e-SIC protocol 12001820269, due 2027-01-26).
"""
from __future__ import annotations

import random
import xml.etree.ElementTree as ET
from pathlib import Path

# Warm-up (15 min) + 1-hour measurement window (07:00-08:00)
WARMUP_S = 900
MEASURE_WINDOW_S = 3600
MEASURE_START_S = WARMUP_S              # 900s
MEASURE_END_S = WARMUP_S + MEASURE_WINDOW_S  # 4500s

# Uncalibrated baseline 1-hour rush-hour demand assumptions (FIXED across EXP-00..06).
# Only EXP-07 & EXP-08 scale car demand by 1.25x as paired saturation stress controls.
BASE_NB_CARS = 640
BASE_SB_CARS = 540
BASE_CROSS_CARS = 760
BASE_PEDESTRIANS = 240
TURN_EVERY_N = 6  # 1 in 6 (~16.7%) of corridor NB/SB cars exit directly onto cross-streets

# Real Corredor ABD trunk lines operated by Next Mobilidade (mixed articulated trolleybus/BRT fleet)
ABD_TRUNK_ROUTES = {"285", "286", "287", "287PIR", "287UBUS"}

# Explicit directional occupancy assumptions + sensitivity grid (C2 fix: never hide behind one weight)
CAR_OCCUPANCY = 1.3
MIXED_BUS_OCCUPANCY = 35.0
PED_OCCUPANCY = 1.0
# (NB peak-direction pax, SB counter-peak pax)
ABD_OCCUPANCY_SENSITIVITY: dict[str, tuple[float, float]] = {
    "low": (40.0, 25.0),
    "mid": (70.0, 40.0),   # Default primary directional assumption
    "high": (110.0, 60.0),
}


def _peak_weighted_departures(
    rng: random.Random,
    n: int,
    start_s: float = float(MEASURE_START_S),
    window_s: float = float(MEASURE_WINDOW_S),
) -> list[float]:
    """
    Generate n departure times inside [start_s + 10, start_s + window_s - 10] with a 30-min peak:
    65% in core peak [start_s + 900, start_s + 2700), 35% in shoulders.
    """
    core_lo = start_s + 900.0
    core_hi = start_s + 2700.0
    end_hi = start_s + window_s - 10.0
    times = []
    for _ in range(n):
        if rng.random() < 0.65:
            t = rng.uniform(core_lo, core_hi)
        else:
            if rng.random() < 0.5:
                t = rng.uniform(start_s + 10.0, core_lo)
            else:
                t = rng.uniform(core_hi, end_hi)
        times.append(round(t, 1))
    times.sort()
    return times


def _apply_peak_out_stagger(
    rng: random.Random,
    times: list[float],
    fraction: float = 0.15,
    start_s: float = float(MEASURE_START_S),
    window_s: float = float(MEASURE_WINDOW_S),
) -> list[float]:
    """
    Shift `fraction` of total corridor cars OUT of the core 30-min peak [start_s+900, start_s+2700)
    cleanly into the morning shoulders [start_s+10, start_s+900) and [start_s+2700, start_s+window_s-10],
    conserving the EXACT same number of trips inside the 1-hour measurement window.
    """
    out = list(times)
    core_lo = start_s + 900.0
    core_hi = start_s + 2700.0
    peak_indices = [i for i, t in enumerate(out) if core_lo <= t < core_hi]
    n_shift = min(len(peak_indices), int(round(len(times) * fraction)))
    if n_shift <= 0:
        return out

    step = len(peak_indices) / n_shift
    chosen = [peak_indices[min(len(peak_indices) - 1, int(k * step))] for k in range(n_shift)]
    for k, idx in enumerate(chosen):
        if k % 2 == 0:
            # Shift cleanly into pre-peak shoulder (07:00-07:15)
            out[idx] = round(rng.uniform(start_s + 10.0, core_lo - 5.0), 1)
        else:
            # Shift cleanly into post-peak shoulder (07:45-08:00)
            out[idx] = round(rng.uniform(core_hi + 5.0, start_s + window_s - 10.0), 1)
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
    Write deterministic SUMO routes file (.rou.xml) with:
      - 15-min warm-up traffic [0, 900s) tagged `wu_*` (excluded from measurement KPIs)
      - 1-hour measured rush-hour traffic [900, 4500s) with identical trip counts across EXP-00..06:
          * Corridor NB & SB cars (~83.3% through + ~16.7% direct exits onto cross-streets)
          * Cross-street cars evenly distributed across the 7 signalized cross-street junctions
            (S01, S02, S03, S05, S06, S07, S09)
          * Real ARTESP Corredor ABD trunk departures (lines 285/286/287/287PIR/287UBUS) stopping
            at GPS-snapped Parada Metropolitana stations (Pilar, Estela, Gilda, Paraíso)
          * Real ARTESP mixed-lane route 196 stopping at GPS-snapped Av. Pereira Barreto stops
          * Crossing pedestrians evenly distributed across all 8 pedestrian-signalized junctions
            (S01, S03, S04, S05, S06, S07, S08, S09)
    """
    rng = random.Random(seed)
    root = ET.Element("routes")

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
    ET.SubElement(
        root, "vType", id="trolleybus", vClass="bus",
        accel="1.05", decel="3.0", sigma="0.25", length="18.5",
        minGap="3.5", tau="1.2", maxSpeed="13.89",
        lcStrategic="1.0", lcCooperative="0.5", lcSpeedGain="0.0", lcKeepRight="0.0",
        color="24,28,34",
    )

    sb_edges = topo["sb_spine_edges"]
    nb_edges = topo["nb_spine_edges"]
    abd_nb_edges = topo["abd_nb_spine_edges"]
    abd_sb_edges = topo["abd_sb_spine_edges"]

    ET.SubElement(root, "route", id="r_pb_sb", edges=" ".join(sb_edges))
    ET.SubElement(root, "route", id="r_pb_nb", edges=" ".join(nb_edges))
    ET.SubElement(root, "route", id="r_abd_nb", edges=" ".join(abd_nb_edges))
    ET.SubElement(root, "route", id="r_abd_sb", edges=" ".join(abd_sb_edges))

    cross_routes = topo["cross_routes"]
    for cr in cross_routes:
        ET.SubElement(root, "route", id=cr["id"], edges=" ".join(cr["edges"]))

    turn_routes = topo.get("turn_routes", [])
    nb_turn_routes = [tr for tr in turn_routes if tr["direction"] == "NB"]
    sb_turn_routes = [tr for tr in turn_routes if tr["direction"] == "SB"]
    for tr in turn_routes:
        ET.SubElement(root, "route", id=tr["id"], edges=" ".join(tr["edges"]))

    # Real snapped GTFS stations/stops (fixes S5!)
    snapped = topo.get("gtfs_stops_snapped", {})
    abd_nb_stops = snapped.get("abd_nb", [])
    abd_sb_stops = snapped.get("abd_sb", [])
    mix_nb_stops = snapped.get("mixed_nb", [])
    mix_sb_stops = snapped.get("mixed_sb", [])

    events: list[tuple[float, str, ET.Element]] = []

    # --- 1. 15-minute warm-up traffic [10, 890s) (25% of hourly shoulder flow, prefix `wu_`) ---
    wu_nb = int(round(BASE_NB_CARS * demand_scale * 0.20))
    wu_sb = int(round(BASE_SB_CARS * demand_scale * 0.20))
    wu_cr = int(round(BASE_CROSS_CARS * demand_scale * 0.20))
    for i in range(wu_nb):
        t = round(rng.uniform(10.0, WARMUP_S - 10.0), 1)
        v = ET.Element("vehicle", id=f"wu_car_nb_{i:04d}", type="car", route="r_pb_nb", depart=f"{t:.1f}", departLane="best", departSpeed="max")
        events.append((t, v.attrib["id"], v))
    for i in range(wu_sb):
        t = round(rng.uniform(10.0, WARMUP_S - 10.0), 1)
        v = ET.Element("vehicle", id=f"wu_car_sb_{i:04d}", type="car", route="r_pb_sb", depart=f"{t:.1f}", departLane="best", departSpeed="max")
        events.append((t, v.attrib["id"], v))
    for i in range(wu_cr):
        t = round(rng.uniform(10.0, WARMUP_S - 10.0), 1)
        cr = cross_routes[i % len(cross_routes)]
        v = ET.Element("vehicle", id=f"wu_cross_{i:04d}", type="cross_car", route=cr["id"], depart=f"{t:.1f}", departLane="best", departSpeed="max")
        events.append((t, v.attrib["id"], v))
    # Warm-up ABD buses (4 per direction evenly spaced across 15 min)
    for d_tag, r_id, st_list in (("nb", "r_abd_nb", abd_nb_stops), ("sb", "r_abd_sb", abd_sb_stops)):
        for k in range(4):
            t = round(60.0 + k * 200.0, 1)
            vid = f"wu_trolley_{d_tag}_{k:02d}"
            v = ET.Element("vehicle", id=vid, type="trolleybus", route=r_id, depart=f"{t:.1f}", departLane="best", departSpeed="max")
            for st in st_list:
                ET.SubElement(v, "stop", lane=st["lane_id"], endPos=f"{st['end_pos_m']:.1f}", duration="20.0", friendlyPos="true")
            events.append((t, vid, v))

    # --- 2. Measured 1-hour rush-hour traffic [900, 4500s) ---
    n_nb = int(round(BASE_NB_CARS * demand_scale))
    n_sb = int(round(BASE_SB_CARS * demand_scale))
    n_cross = int(round(BASE_CROSS_CARS * demand_scale))

    nb_times = _peak_weighted_departures(rng, n_nb)
    sb_times = _peak_weighted_departures(rng, n_sb)
    cross_times = _peak_weighted_departures(rng, n_cross)

    if stagger_fraction > 0.0:
        # Isolated RNG preserves Common Random Numbers (CRN) for bus dwells & ped departures (N7)
        stagger_rng = random.Random(seed + 10_000)
        nb_times = _apply_peak_out_stagger(stagger_rng, nb_times, fraction=stagger_fraction)
        sb_times = _apply_peak_out_stagger(stagger_rng, sb_times, fraction=stagger_fraction)

    # Corridor NB cars (~83.3% through + ~16.7% direct exits onto side streets)
    for i, t in enumerate(nb_times):
        if nb_turn_routes and (i % TURN_EVERY_N == 0):
            tr = nb_turn_routes[(i // TURN_EVERY_N) % len(nb_turn_routes)]
            rid = tr["id"]
            vid = f"car_nb_turn_{i:04d}"
        else:
            rid = "r_pb_nb"
            vid = f"car_nb_{i:04d}"
        v = ET.Element("vehicle", id=vid, type="car", route=rid, depart=f"{t:.1f}", departLane="best", departSpeed="max")
        events.append((t, vid, v))

    # Corridor SB cars (~83.3% through + ~16.7% direct exits onto side streets)
    for i, t in enumerate(sb_times):
        if sb_turn_routes and (i % TURN_EVERY_N == 0):
            tr = sb_turn_routes[(i // TURN_EVERY_N) % len(sb_turn_routes)]
            rid = tr["id"]
            vid = f"car_sb_turn_{i:04d}"
        else:
            rid = "r_pb_sb"
            vid = f"car_sb_{i:04d}"
        v = ET.Element("vehicle", id=vid, type="car", route=rid, depart=f"{t:.1f}", departLane="best", departSpeed="max")
        events.append((t, vid, v))

    # Cross-street cars distributed evenly across the 7 signalized cross-street junctions
    tls_groups: dict[str, list[dict]] = {}
    for cr in cross_routes:
        tls_groups.setdefault(cr["tls_id"], []).append(cr)
    tls_keys = sorted(tls_groups.keys())
    for i, t in enumerate(cross_times):
        tk = tls_keys[i % len(tls_keys)]
        grp = tls_groups[tk]
        cr = grp[(i // len(tls_keys)) % len(grp)]
        v = ET.Element("vehicle", id=f"cross_{i:04d}", type="cross_car", route=cr["id"], depart=f"{t:.1f}", departLane="best", departSpeed="max")
        events.append((t, v.attrib["id"], v))

    # Real ARTESP GTFS weekday buses departing in 07:00-08:00 -> shifted into [900, 4500s)
    gtfs_hour_buses = [
        b for b in gtfs["weekday_peak_departures"]
        if 0 <= b["dep_offset_sec_from_0700"] < MEASURE_WINDOW_S
    ]

    n_trolleys = 0
    n_mixed_buses = 0
    for i, b in enumerate(gtfs_hour_buses):
        t = round(MEASURE_START_S + max(10.0, float(b["dep_offset_sec_from_0700"])), 1)
        is_nb = b["direction"] == "NB"
        rshort = b["route_short_name"]
        is_abd = rshort in ABD_TRUNK_ROUTES

        if is_abd:
            n_trolleys += 1
            vtype = "trolleybus"
            vid = f"trolley_{b['direction'].lower()}_{rshort}_{i:03d}"
            route_id = "r_abd_nb" if is_nb else "r_abd_sb"
            stop_objs = abd_nb_stops if is_nb else abd_sb_stops
            dwell_lo, dwell_hi = 16.0, 28.0
        else:
            n_mixed_buses += 1
            vtype = "bus"
            vid = f"bus_{b['direction'].lower()}_{rshort}_{i:03d}"
            route_id = "r_pb_nb" if is_nb else "r_pb_sb"
            stop_objs = mix_nb_stops if is_nb else mix_sb_stops
            dwell_lo, dwell_hi = 12.0, 22.0

        v = ET.Element("vehicle", id=vid, type=vtype, route=route_id, depart=f"{t:.1f}", departLane="best", departSpeed="max")
        for st in stop_objs:
            dwell = round(rng.uniform(dwell_lo, dwell_hi), 1)
            ET.SubElement(v, "stop", lane=st["lane_id"], endPos=f"{st['end_pos_m']:.1f}", duration=f"{dwell:.1f}", friendlyPos="true")
        events.append((t, vid, v))

    # Pedestrians distributed evenly across all pedestrian-signalized intersections (incl. S04!)
    ped_routes = topo["ped_routes"]
    ped_times = _peak_weighted_departures(rng, BASE_PEDESTRIANS)
    n_peds_written = 0
    if ped_routes:
        ped_tls_groups: dict[str, list[dict]] = {}
        for pr in ped_routes:
            ped_tls_groups.setdefault(pr["tls_id"], []).append(pr)
        ped_tls_keys = sorted(ped_tls_groups.keys())
        for i, t in enumerate(ped_times):
            pk = ped_tls_keys[i % len(ped_tls_keys)]
            pgrp = ped_tls_groups[pk]
            pr = pgrp[(i // len(ped_tls_keys)) % len(pgrp)]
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
        "warmup_s": WARMUP_S,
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
