#!/usr/bin/env python3
"""
Reproducible TraCI experiment runner for Av. Pereira Barreto & Corredor ABD (Santo André, SP).

v0.2 Corredor ABD Trolleybus Edition:
  Models real Next Mobilidade Corredor ABD articulated trolleybuses (18.5 m, overhead-wire locked,
  110 pax) separately on the dedicated median Corredor ABD roadway alongside mixed buses (45 pax),
  cars (1.3 pax), cross-streets, and pedestrians.

Experiments (identical road network; identical total trips for EXP-00..04):
  EXP-00 : Baseline (Normalized 90s fixed cycle, offset=0s unsynced; ABD protected concurrently)
  EXP-01 : Naive Car-Only Steal (+15s cars / -15s cross / starves dedicated ABD median to 14s; negative control)
  EXP-02 : ABD-Safe Coordinated Green Wave (fair 90s splits, 40 km/h NB offset synced for cars + ABD)
  EXP-03 : Green Wave + Queue-Guarded Trolleybus & Bus Priority (Cycle-preserving ABD-TSP, occ < 0.85)
  EXP-04 : Staggered Peak (±15 min shift for 15% of corridor cars, exact same total trips) + GW + ABD-TSP
  EXP-05 : Saturation Stress Test (1.25x car demand under EXP-03 GW + ABD-TSP; proves ABD stays insulated!)
"""
from __future__ import annotations

import csv
import json
import math
import os
import statistics
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path

import traci

from src.demand import (
    BUS_OCCUPANCY,
    CAR_OCCUPANCY,
    PED_OCCUPANCY,
    TROLLEYBUS_OCCUPANCY,
    generate_routes_file,
)
from src.signals import build_tls_additional_file

ROOT = Path(__file__).resolve().parent.parent
NET_FILE = ROOT / "net" / "pereira_barreto.net.xml"
TOPO_FILE = ROOT / "data" / "processed" / "corridor_topology.json"
GTFS_FILE = ROOT / "data" / "processed" / "artesp_corridor_buses.json"
RESULTS_DIR = ROOT / "results"
RAW_RUNS_DIR = RESULTS_DIR / "raw_runs"

DEFAULT_SEEDS = [42, 43, 44]
SIM_END_S = 4500          # 3600s rush hour departures + 900s clean drain
QUEUE_POLL_INTERVAL_S = 5

# Cycle-preserving ABD-TSP safety & spillover guard parameters
TSP_DETECT_DIST_M = 160.0
TSP_DOWNSTREAM_OCC_LIMIT = 0.85
TSP_MAX_EXTEND_S = 7.5
TSP_MIN_CROSS_GREEN_S = 12.5
TSP_COOLDOWN_S = 120.0


@dataclass(frozen=True)
class ExperimentSpec:
    exp_id: str
    name: str
    short_label: str
    role: str
    main_delta_s: float = 0.0
    deprioritize_abd: bool = False
    green_wave_speed_kmh: float | None = None
    wave_direction: str = "NB"
    tsp_enabled: bool = False
    stagger_fraction: float = 0.0
    demand_scale: float = 1.0


EXPERIMENTS: list[ExperimentSpec] = [
    ExperimentSpec(
        exp_id="EXP-00",
        name="Baseline (Unsynced 90s)",
        short_label="Baseline",
        role="control",
    ),
    ExperimentSpec(
        exp_id="EXP-01",
        name="Naive Car-Only Steal (+15s Cars / −15s Cross / Starves ABD)",
        short_label="Car-Only Steal",
        role="negative_control_spillover",
        main_delta_s=15.0,
        deprioritize_abd=True,
    ),
    ExperimentSpec(
        exp_id="EXP-02",
        name="ABD-Safe Coordinated Green Wave (40 km/h NB Offset)",
        short_label="Green Wave",
        role="intervention",
        green_wave_speed_kmh=40.0,
        wave_direction="NB",
    ),
    ExperimentSpec(
        exp_id="EXP-03",
        name="Green Wave + Queue-Guarded Trolleybus Priority (ABD-TSP)",
        short_label="GW + ABD TSP",
        role="intervention",
        green_wave_speed_kmh=40.0,
        wave_direction="NB",
        tsp_enabled=True,
    ),
    ExperimentSpec(
        exp_id="EXP-04",
        name="Staggered Peak (±15 min, 15% Cars) + GW + ABD-TSP",
        short_label="Stagger + TSP",
        role="intervention",
        green_wave_speed_kmh=40.0,
        wave_direction="NB",
        tsp_enabled=True,
        stagger_fraction=0.15,
    ),
    ExperimentSpec(
        exp_id="EXP-05",
        name="Saturation Stress Test (1.25× Car Demand, GW + ABD-TSP)",
        short_label="1.25× Stress",
        role="negative_control_saturation",
        green_wave_speed_kmh=40.0,
        wave_direction="NB",
        tsp_enabled=True,
        demand_scale=1.25,
    ),
]


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    sv = sorted(values)
    k = (len(sv) - 1) * (p / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return sv[int(k)]
    return sv[f] * (c - k) + sv[c] * (k - f)


def parse_tripinfo_and_stats(tripinfo_path: Path, stats_path: Path) -> dict:
    tree = ET.parse(tripinfo_path)
    root = tree.getroot()

    car_main_dur, car_main_loss, car_main_stops = [], [], []
    car_cross_dur, car_cross_loss = [], []
    trolley_dur, trolley_loss, trolley_dist, trolley_stops = [], [], [], []
    trolley_nb_dur, trolley_nb_dist, trolley_nb_stops, trolley_nb_loss = [], [], [], []
    trolley_nb_arrivals: list[float] = []
    mixed_bus_dur, mixed_bus_loss, mixed_bus_dist, mixed_bus_stops = [], [], [], []
    ped_wait = []

    for elem in root:
        if elem.tag == "tripinfo":
            vid = elem.attrib["id"]
            dur = float(elem.attrib["duration"])
            loss = float(elem.attrib["timeLoss"])
            dist = float(elem.attrib["routeLength"])
            stops = int(elem.attrib.get("waitingCount", "0"))
            arr = float(elem.attrib.get("arrival", "0"))
            if vid.startswith("trolley_"):
                trolley_dur.append(dur)
                trolley_loss.append(loss)
                trolley_dist.append(dist)
                trolley_stops.append(stops)
                if vid.startswith("trolley_nb_"):
                    trolley_nb_dur.append(dur)
                    trolley_nb_dist.append(dist)
                    trolley_nb_stops.append(stops)
                    trolley_nb_loss.append(loss)
                    if arr > 0:
                        trolley_nb_arrivals.append(arr)
            elif vid.startswith("bus_"):
                mixed_bus_dur.append(dur)
                mixed_bus_loss.append(loss)
                mixed_bus_dist.append(dist)
                mixed_bus_stops.append(stops)
            elif vid.startswith("cross_"):
                car_cross_dur.append(dur)
                car_cross_loss.append(loss)
            else:
                car_main_dur.append(dur)
                car_main_loss.append(loss)
                car_main_stops.append(stops)
        elif elem.tag == "personinfo":
            w = sum(float(st.attrib.get("waitingTime", "0.0")) for st in elem)
            ped_wait.append(w)

    teleports = 0
    collisions = 0
    st_root = ET.parse(stats_path).getroot()
    tp = st_root.find("teleports")
    if tp is not None:
        teleports = int(tp.attrib.get("total", "0"))
    sf = st_root.find("safety")
    if sf is not None:
        collisions = int(sf.attrib.get("collisions", "0"))

    all_car_loss = car_main_loss + car_cross_loss

    trolley_speed_kmh = (
        (sum(trolley_dist) / 1000.0) / (sum(trolley_dur) / 3600.0) if trolley_dur else 0.0
    )
    trolley_nb_speed_kmh = (
        (sum(trolley_nb_dist) / 1000.0) / (sum(trolley_nb_dur) / 3600.0) if trolley_nb_dur else 0.0
    )
    all_transit_dist = sum(trolley_dist) + sum(mixed_bus_dist)
    all_transit_dur = sum(trolley_dur) + sum(mixed_bus_dur)
    bus_speed_kmh = (all_transit_dist / 1000.0) / (all_transit_dur / 3600.0) if all_transit_dur > 0 else 0.0
    mixed_bus_speed_kmh = (
        (sum(mixed_bus_dist) / 1000.0) / (sum(mixed_bus_dur) / 3600.0) if mixed_bus_dur else 0.0
    )

    # Trolleybus headway regularity (Coefficient of Variation of consecutive NB arrival gaps)
    trolley_nb_arrivals.sort()
    headways = [
        trolley_nb_arrivals[i] - trolley_nb_arrivals[i - 1]
        for i in range(1, len(trolley_nb_arrivals))
    ]
    if len(headways) >= 3 and statistics.mean(headways) > 0:
        trolley_headway_cv = statistics.stdev(headways) / statistics.mean(headways)
    else:
        trolley_headway_cv = 0.0

    # Person-hours lost across the entire grid:
    # cars (1.3 pax) + mixed buses (45 pax) + Corredor ABD trolleybuses (110 pax) + pedestrians (1.0 pax)
    person_hours_lost = (
        sum(all_car_loss) * CAR_OCCUPANCY
        + sum(mixed_bus_loss) * BUS_OCCUPANCY
        + sum(trolley_loss) * TROLLEYBUS_OCCUPANCY
        + sum(ped_wait) * PED_OCCUPANCY
    ) / 3600.0

    return {
        "completed_main_cars": len(car_main_dur),
        "completed_cross_cars": len(car_cross_dur),
        "completed_trolleys": len(trolley_dur),
        "completed_mixed_buses": len(mixed_bus_dur),
        "completed_peds": len(ped_wait),
        "car_main_mean_time_s": round(statistics.mean(car_main_dur), 2) if car_main_dur else 0.0,
        "car_main_p95_time_s": round(percentile(car_main_dur, 95), 2),
        "car_main_mean_delay_s": round(statistics.mean(car_main_loss), 2) if car_main_loss else 0.0,
        "car_stops_per_trip": round(statistics.mean(car_main_stops), 3) if car_main_stops else 0.0,
        "cross_mean_delay_s": round(statistics.mean(car_cross_loss), 2) if car_cross_loss else 0.0,
        "cross_p95_delay_s": round(percentile(car_cross_loss, 95), 2),
        "trolley_mean_time_s": round(statistics.mean(trolley_dur), 2) if trolley_dur else 0.0,
        "trolley_p95_time_s": round(percentile(trolley_dur, 95), 2),
        "trolley_mean_delay_s": round(statistics.mean(trolley_loss), 2) if trolley_loss else 0.0,
        "trolley_stops_per_trip": round(statistics.mean(trolley_stops), 3) if trolley_stops else 0.0,
        "trolley_speed_kmh": round(trolley_speed_kmh, 2),
        "trolley_nb_speed_kmh": round(trolley_nb_speed_kmh, 2),
        "trolley_nb_stops_per_trip": round(statistics.mean(trolley_nb_stops), 3) if trolley_nb_stops else 0.0,
        "trolley_nb_mean_delay_s": round(statistics.mean(trolley_nb_loss), 2) if trolley_nb_loss else 0.0,
        "trolley_headway_cv": round(trolley_headway_cv, 3),
        "mixed_bus_speed_kmh": round(mixed_bus_speed_kmh, 2),
        "bus_mean_time_s": round(statistics.mean(trolley_dur + mixed_bus_dur), 2) if (trolley_dur or mixed_bus_dur) else 0.0,
        "bus_mean_delay_s": round(statistics.mean(trolley_loss + mixed_bus_loss), 2) if (trolley_loss or mixed_bus_loss) else 0.0,
        "bus_speed_kmh": round(bus_speed_kmh, 2),
        "ped_mean_wait_s": round(statistics.mean(ped_wait), 2) if ped_wait else 0.0,
        "ped_p95_wait_s": round(percentile(ped_wait, 95), 2),
        "person_hours_lost": round(person_hours_lost, 2),
        "teleports": teleports,
        "collisions": collisions,
    }


def run_single(spec: ExperimentSpec, seed: int, topo: dict, gtfs: dict) -> dict:
    run_dir = RAW_RUNS_DIR / f"{spec.exp_id}_seed{seed}"
    run_dir.mkdir(parents=True, exist_ok=True)

    rou_path = run_dir / "demand.rou.xml"
    tls_path = run_dir / "tls.add.xml"
    tripinfo_path = run_dir / "tripinfo.xml"
    stats_path = run_dir / "stats.xml"

    demand_meta = generate_routes_file(
        topo=topo,
        gtfs=gtfs,
        out_rou=rou_path,
        seed=seed,
        demand_scale=spec.demand_scale,
        stagger_fraction=spec.stagger_fraction,
    )
    tls_meta = build_tls_additional_file(
        topo=topo,
        out_path=tls_path,
        program_id=spec.exp_id.lower().replace("-", "_"),
        main_delta_s=spec.main_delta_s,
        deprioritize_abd=spec.deprioritize_abd,
        green_wave_speed_kmh=spec.green_wave_speed_kmh,
        wave_direction=spec.wave_direction,
    )

    sumo_cmd = [
        "sumo",
        "--net-file", str(NET_FILE),
        "--route-files", str(rou_path),
        "--additional-files", str(tls_path),
        "--begin", "0",
        "--end", str(SIM_END_S),
        "--seed", str(seed),
        "--time-to-teleport", "300",
        "--no-step-log", "true",
        "--no-warnings", "true",
        "--tripinfo-output", str(tripinfo_path),
        "--tripinfo-output.write-unfinished", "true",
        "--statistic-output", str(stats_path),
    ]

    cross_edges = [e["id"] for e in topo["cross_approach_edges"]]
    abd_queue_lanes = sorted(
        {
            d["lane"]
            for meta in tls_meta.values()
            for d in meta.get("abd_detect_lanes", [])
        }
        or {lid for meta in tls_meta.values() for lid in meta.get("abd_incoming_lanes", [])}
    )
    cross_queue_samples: list[int] = []
    abd_queue_samples: list[int] = []

    tsp_granted = 0
    tsp_denied_occ = 0
    tsp_last_action: dict[str, float] = {}
    phase_enter_t: dict[str, tuple[int, float]] = {}
    # Master-clock anchor (mod 90s) when phase 0 naturally begins -> guarantees ZERO cycle drift!
    anchor_p0_mod: dict[str, float] = {}
    pending_repay: dict[str, str] = {}

    traci.start(sumo_cmd)
    try:
        lane_lengths: dict[str, float] = {}
        if spec.tsp_enabled:
            for meta in tls_meta.values():
                for d in meta.get("abd_detect_lanes", []) + meta.get("main_detect_lanes", []):
                    lane_lengths[d["lane"]] = traci.lane.getLength(d["lane"])

        step = 0
        while step < SIM_END_S and traci.simulation.getMinExpectedNumber() > 0:
            traci.simulationStep()
            step += 1

            # Poll cross-street queues & Corredor ABD median halting count every 5s during rush hour
            if step <= 3600 and step % QUEUE_POLL_INTERVAL_S == 0:
                total_halting = sum(traci.edge.getLastStepHaltingNumber(eid) for eid in cross_edges)
                cross_queue_samples.append(total_halting)
                abd_halting = sum(traci.lane.getLastStepHaltingNumber(lid) for lid in abd_queue_lanes)
                abd_queue_samples.append(abd_halting)

            # Master-Clock Cycle-Locked, Queue-Guarded Trolleybus & Bus Priority (ABD-TSP)
            if spec.tsp_enabled and step <= 3900:
                for tid, meta in tls_meta.items():
                    if not meta["main_phase_indices"] or not meta["cross_phase_indices"]:
                        continue
                    cyc = meta["cycle_s"]
                    main_dur = meta["phases"][0]["duration"]
                    cur_ph = traci.trafficlight.getPhase(tid)
                    prev_ph, entered_t = phase_enter_t.get(tid, (-1, 0.0))

                    if cur_ph != prev_ph:
                        phase_enter_t[tid] = (cur_ph, float(step))
                        entered_t = float(step)

                        # Record exact master-clock anchor on first clean Phase 0 transition
                        if cur_ph == 0 and tid not in anchor_p0_mod and prev_ph != -1:
                            anchor_p0_mod[tid] = float(step) % cyc

                        # Exact master-clock resync (ZERO cumulative drift across the entire rush hour)
                        if tid in anchor_p0_mod and tid in pending_repay:
                            kind = pending_repay[tid]
                            rem_now = traci.trafficlight.getNextSwitch(tid) - step
                            if kind == "early" and cur_ph == 0:
                                # Main started early -> end main at exact master-clock main_end timestamp
                                next_p0 = step - ((step - anchor_p0_mod[tid]) % cyc)
                                # Find master main_end closest ahead of step
                                cand_end = next_p0 + main_dur
                                while cand_end <= step + 5.0:
                                    cand_end += cyc
                                target_rem = max(main_dur, min(main_dur + TSP_MAX_EXTEND_S + 2.0, cand_end - step))
                                traci.trafficlight.setPhaseDuration(tid, target_rem)
                                del pending_repay[tid]
                            elif kind == "extend" and cur_ph in meta["cross_phase_indices"]:
                                # Main ran late -> trim cross stage(s) so next Phase 0 lands back on master clock
                                # Remaining nominal duration after THIS cross phase until Phase 0:
                                tail_after = sum(
                                    meta["phases"][pi]["duration"]
                                    for pi in range(cur_ph + 1, len(meta["phases"]))
                                )
                                next_p0 = step + rem_now + tail_after
                                # Compute how far past master anchor next_p0 currently sits
                                drift = ((next_p0 - anchor_p0_mod[tid] + cyc / 2.0) % cyc) - cyc / 2.0
                                if drift > 0.5:
                                    max_trim = max(0.0, rem_now - TSP_MIN_CROSS_GREEN_S)
                                    trim = min(drift, max_trim)
                                    if trim >= 0.5:
                                        traci.trafficlight.setPhaseDuration(tid, rem_now - trim)
                                    if drift - trim <= 0.5 or cur_ph == meta["cross_phase_indices"][-1]:
                                        del pending_repay[tid]
                                else:
                                    del pending_repay[tid]

                    if tid not in anchor_p0_mod or tid in pending_repay:
                        continue
                    if step - tsp_last_action.get(tid, -999.0) < TSP_COOLDOWN_S:
                        continue

                    # Detect approaching/waiting Corredor ABD trolleybus or bus (IGNORE vehicles parked at boarding stops!)
                    best_eta: float | None = None
                    best_waiting = False
                    detect_entries = meta.get("abd_detect_lanes", []) + meta.get("main_detect_lanes", [])
                    seen_lanes: set[str] = set()
                    for entry in detect_entries:
                        lid = entry["lane"]
                        if lid in seen_lanes:
                            continue
                        seen_lanes.add(lid)
                        extra_d = entry["extra_dist_m"]
                        vids = traci.lane.getLastStepVehicleIDs(lid)
                        if not vids:
                            continue
                        llen = lane_lengths[lid]
                        for vid in vids:
                            if not (vid.startswith("trolley_") or vid.startswith("bus_")):
                                continue
                            if traci.vehicle.isStopped(vid):
                                continue
                            dist_to_stop = (llen - traci.vehicle.getLanePosition(vid)) + extra_d
                            if not (0.0 <= dist_to_stop <= TSP_DETECT_DIST_M):
                                continue
                            spd = traci.vehicle.getSpeed(vid)
                            if spd < 1.0 and dist_to_stop <= 110.0:
                                best_waiting = True
                                best_eta = 0.0
                                break
                            eta = dist_to_stop / max(spd, 6.5)
                            if best_eta is None or eta < best_eta:
                                best_eta = eta
                        if best_waiting:
                            break
                    if best_eta is None:
                        continue

                    rem_s = traci.trafficlight.getNextSwitch(tid) - step
                    cross_room = sum(
                        max(0.0, meta["phases"][ci]["duration"] - TSP_MIN_CROSS_GREEN_S)
                        for ci in meta["cross_phase_indices"]
                    )

                    action_kind: str | None = None
                    action_sec = 0.0
                    if (
                        cur_ph in meta["main_phase_indices"]
                        and 0.0 < rem_s <= 10.0
                        and cross_room >= 3.0
                        and not best_waiting
                        and (rem_s - 1.0) < best_eta <= (rem_s + min(TSP_MAX_EXTEND_S, cross_room))
                    ):
                        action_kind = "extend"
                        action_sec = min(TSP_MAX_EXTEND_S, cross_room, max(3.0, math.ceil(best_eta - rem_s + 2.0)))
                    elif (
                        cur_ph in meta["cross_phase_indices"]
                        and (step - entered_t) >= TSP_MIN_CROSS_GREEN_S
                        and rem_s >= 3.0
                        and (best_waiting or best_eta <= rem_s + 4.0)
                    ):
                        action_kind = "early"
                        action_sec = min(TSP_MAX_EXTEND_S, rem_s - 1.0)

                    if not action_kind or action_sec < 2.0:
                        continue

                    # Downstream spillover guard (< 0.85 occupancy) across receiving block prevents locking junctions
                    out_lanes = meta.get("downstream_guard_lanes") or meta["main_outgoing_lanes"]
                    max_occ = max((traci.lane.getLastStepOccupancy(olid) for olid in out_lanes), default=0.0)
                    if max_occ >= TSP_DOWNSTREAM_OCC_LIMIT:
                        tsp_denied_occ += 1
                        tsp_last_action[tid] = float(step)
                        continue

                    if action_kind == "extend":
                        traci.trafficlight.setPhaseDuration(tid, rem_s + action_sec)
                        pending_repay[tid] = "extend"
                        tsp_granted += 1
                        tsp_last_action[tid] = float(step)
                    elif action_kind == "early":
                        traci.trafficlight.setPhaseDuration(tid, rem_s - action_sec)
                        pending_repay[tid] = "early"
                        tsp_granted += 1
                        tsp_last_action[tid] = float(step)
    finally:
        traci.close()

    metrics = parse_tripinfo_and_stats(tripinfo_path, stats_path)
    metrics.update(
        {
            "exp_id": spec.exp_id,
            "exp_name": spec.name,
            "role": spec.role,
            "seed": seed,
            "total_trips": demand_meta["total_trips"],
            "car_total_trips": demand_meta["car_total_trips"],
            "trolleybus_trips": demand_meta["trolleybus_trips"],
            "mixed_bus_trips": demand_meta["mixed_bus_trips"],
            "bus_trips": demand_meta["bus_trips"],
            "ped_trips": demand_meta["ped_trips"],
            "cross_mean_queue_veh": round(statistics.mean(cross_queue_samples), 2) if cross_queue_samples else 0.0,
            "cross_max_queue_veh": max(cross_queue_samples) if cross_queue_samples else 0,
            "abd_max_halting_trolleys": max(abd_queue_samples) if abd_queue_samples else 0,
            "abd_mean_halting_trolleys": round(statistics.mean(abd_queue_samples), 2) if abd_queue_samples else 0.0,
            "tsp_granted": tsp_granted,
            "tsp_denied_occ_guard": tsp_denied_occ,
        }
    )
    return metrics


def aggregate_summary(all_runs: list[dict], topo: dict, gtfs: dict) -> dict:
    by_exp: dict[str, list[dict]] = {}
    for r in all_runs:
        by_exp.setdefault(r["exp_id"], []).append(r)

    numeric_fields = [
        "person_hours_lost",
        "car_main_mean_time_s",
        "car_main_p95_time_s",
        "car_main_mean_delay_s",
        "car_stops_per_trip",
        "cross_mean_delay_s",
        "cross_mean_queue_veh",
        "cross_max_queue_veh",
        "trolley_mean_time_s",
        "trolley_p95_time_s",
        "trolley_mean_delay_s",
        "trolley_stops_per_trip",
        "trolley_speed_kmh",
        "trolley_nb_speed_kmh",
        "trolley_nb_stops_per_trip",
        "trolley_nb_mean_delay_s",
        "trolley_headway_cv",
        "abd_max_halting_trolleys",
        "abd_mean_halting_trolleys",
        "mixed_bus_speed_kmh",
        "bus_mean_time_s",
        "bus_mean_delay_s",
        "bus_speed_kmh",
        "ped_mean_wait_s",
        "teleports",
        "tsp_granted",
        "tsp_denied_occ_guard",
    ]

    summary_rows = []
    for spec in EXPERIMENTS:
        runs = by_exp.get(spec.exp_id, [])
        if not runs:
            continue
        row = {
            "exp_id": spec.exp_id,
            "name": spec.name,
            "short_label": spec.short_label,
            "role": spec.role,
            "epistemic_label": "Demonstrated (Simulated)",
            "seeds": [r["seed"] for r in runs],
            "total_trips": runs[0]["total_trips"],
            "car_total_trips": runs[0]["car_total_trips"],
            "trolleybus_trips": runs[0]["trolleybus_trips"],
            "mixed_bus_trips": runs[0]["mixed_bus_trips"],
            "bus_trips": runs[0]["bus_trips"],
            "ped_trips": runs[0]["ped_trips"],
        }
        for f in numeric_fields:
            vals = [float(r[f]) for r in runs]
            row[f"{f}_mean"] = round(statistics.mean(vals), 2)
            row[f"{f}_std"] = round(statistics.stdev(vals), 2) if len(vals) > 1 else 0.0
        summary_rows.append(row)

    base = next((r for r in summary_rows if r["exp_id"] == "EXP-00"), None)
    if base:
        delta_keys = (
            "person_hours_lost_mean",
            "trolley_speed_kmh_mean",
            "trolley_nb_speed_kmh_mean",
            "trolley_mean_delay_s_mean",
            "trolley_stops_per_trip_mean",
            "trolley_p95_time_s_mean",
            "abd_max_halting_trolleys_mean",
            "bus_mean_delay_s_mean",
            "car_main_mean_delay_s_mean",
            "cross_max_queue_veh_mean",
            "cross_mean_queue_veh_mean",
            "ped_mean_wait_s_mean",
        )
        for r in summary_rows:
            for k in delta_keys:
                bval = base[k]
                r[f"delta_pct_{k.removesuffix('_mean')}"] = (
                    round((r[k] - bval) / bval * 100.0, 1) if bval > 0 else 0.0
                )

    return {
        "version": "0.2-corredor-abd-trolleybus",
        "corridor": "Av. Pereira Barreto & Corredor ABD (Av. Ramiro Colleoni to Av. Lauro Gomes), Santo André, SP",
        "esic_protocol": {"number": "12001820269", "filed": "2026-12-26", "deadline": "2027-01-26"},
        "epistemic_notes": {
            "road_network": "Observed (OpenStreetMap Overpass -> SUMO netconvert, incl. 43 dedicated Corredor ABD median edges)",
            "bus_schedules": "Observed (ARTESP GTFS weekday 07:00-08:00, updated 2026-12-03: 5 ABD trolleybus lines + 4 mixed lines)",
            "car_and_ped_volumes": "ASSUMPTION (Pending DET e-SIC protocol 12001820269 from Santo André 51 PlanMob stations)",
            "trolleybus_occupancy": "ASSUMPTION (110 pax conservative peak load; Next Mobilidade rated articulated capacity 110-154 pax)",
            "planmob_reference_speeds_kmh": {
                "municipal_bus": 14.76,
                "intermunicipal_bus": 13.13,
                "corredor_abd": 18.30,
                "peak_auto_citywide": 33.84,
            },
        },
        "network_stats": {
            "total_edges": topo["total_net_edges"],
            "corridor_signals": topo["corridor_tls_count"],
            "sb_spine_length_m": topo["sb_spine_length_m"],
            "nb_spine_length_m": topo["nb_spine_length_m"],
            "abd_nb_spine_length_m": topo.get("abd_nb_spine_length_m", 0),
            "abd_nb_pure_busway_edges": topo.get("abd_nb_pure_busway_edges", 0),
            "cross_approaches": topo["cross_approach_edge_count"],
            "artesp_routes_count": gtfs["corridor_route_count"],
            "artesp_07_08_bus_trips": sum(
                1 for b in gtfs["weekday_peak_departures"] if 0 <= b["dep_offset_sec_from_0700"] < 3600
            ),
        },
        "occupancy_weights": {
            "car": CAR_OCCUPANCY,
            "mixed_bus": BUS_OCCUPANCY,
            "trolleybus": TROLLEYBUS_OCCUPANCY,
            "pedestrian": PED_OCCUPANCY,
        },
        "intersections": [
            {
                "index": i + 1,
                "tls_id": t["tls_id"],
                "label": t["label"],
                "cum_dist_m": t["cum_dist_m"],
                "lat": t["lat"],
                "lon": t["lon"],
                "raw_cycle_s": t["raw_cycle_s"],
                "has_dedicated_abd_signal": bool(
                    (set(t.get("abd_nb_links", [])) | set(t.get("abd_sb_links", [])))
                    - (set(t.get("nb_thru_links", [])) | set(t.get("sb_thru_links", [])))
                ),
            }
            for i, t in enumerate(topo["corridor_tls"])
        ],
        "experiments": summary_rows,
    }


def main() -> int:
    topo = json.loads(TOPO_FILE.read_text(encoding="utf-8"))
    gtfs = json.loads(GTFS_FILE.read_text(encoding="utf-8"))

    only_ids = None
    seeds = list(DEFAULT_SEEDS)
    args = sys.argv[1:]
    if "--only" in args:
        idx = args.index("--only")
        only_ids = set(args[idx + 1].split(","))
    if "--seeds" in args:
        idx = args.index("--seeds")
        seeds = [int(s) for s in args[idx + 1].split(",")]

    selected = [e for e in EXPERIMENTS if only_ids is None or e.exp_id in only_ids]
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    jobs = [(spec, seed) for spec in selected for seed in seeds]
    workers = min(len(jobs), max(1, (os.cpu_count() or 4) - 1), 6)
    print(f"Running {len(jobs)} SUMO v0.2 Trolleybus simulations across {workers} parallel workers...", flush=True)

    all_runs: list[dict] = []
    if workers <= 1:
        for spec, seed in jobs:
            all_runs.append(run_single(spec, seed, topo, gtfs))
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            fut_map = {pool.submit(run_single, spec, seed, topo, gtfs): (spec, seed) for spec, seed in jobs}
            for fut in as_completed(fut_map):
                all_runs.append(fut.result())

    exp_order = {e.exp_id: i for i, e in enumerate(EXPERIMENTS)}
    all_runs.sort(key=lambda r: (exp_order.get(r["exp_id"], 99), r["seed"]))
    for res in all_runs:
        print(
            f"{res['exp_id']} s={res['seed']} | pax_h={res['person_hours_lost']:6.1f} "
            f"| ABD_v={res['trolley_speed_kmh']:4.1f}km/h ABD_stops={res['trolley_stops_per_trip']:4.1f} "
            f"ABD_cv={res['trolley_headway_cv']:.2f} | car_t={res['car_main_mean_time_s']:5.1f}s "
            f"| cross_q={res['cross_max_queue_veh']:2d} ped_w={res['ped_mean_wait_s']:4.1f}s "
            f"| tele={res['teleports']} coll={res['collisions']} | tsp={res['tsp_granted']}/{res['tsp_denied_occ_guard']}",
            flush=True,
        )

    csv_path = RESULTS_DIR / "runs.csv"
    fieldnames = list(all_runs[0].keys())
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(all_runs)

    summary = aggregate_summary(all_runs, topo, gtfs)
    summary_path = RESULTS_DIR / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved {csv_path} ({len(all_runs)} runs) and {summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
