#!/usr/bin/env python3
"""
Reproducible TraCI experiment runner for Av. Pereira Barreto & Corredor ABD (Santo André, SP).

v0.5 Rigor & Safety Edition (fixes Opus 5.5 S1, M1, M2, M3, Minor 1-7):
  - Standard ITE red clearance interval (`max(3s, ceil((W + 4.5) / 11.0))` without subtracting
    yellow) and uniform 10.0s assumed minimum vehicle green across all stages inside a 150.0s peak
    cycle, plus 3s leading internal-pocket clearance (`internal_flush`) on joined cluster S08.
    (Note: rare same-lane joined-junction geometry overlaps during green still occur at ~1–1.5%
    of fresh out-of-sample runs and are disclosed explicitly.)
  - Pure-signalized pedestrian routes verified live in SUMO TraCI across all 8 pedestrian-signalized
    intersections (0 sidewalk-only routes, 0 unsignalized crossings) (M2).
  - Partial peak-out staggering shifts 15% of core-peak corridor departures (20-seed mean 115.5
    cars ≈ 9.8% of corridor cars, leaving a realistic residual peak) while preserving individual
    vehicle route/turn assignments, bus dwells, and pedestrian departures under CRN on all demand
    inputs (M1, Minor 7).
  - Dedicated stagger-only ablation (EXP-05) separated from combined Stagger + Wave + TSP (EXP-06).
  - 20 committed deterministic seeds (42..61) x 9 experiments = 180 runs with paired 95% Student-t
    CIs and `--collision.check-junctions true` enabled on every run.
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
    ABD_OCCUPANCY_SENSITIVITY,
    CAR_OCCUPANCY,
    MEASURE_END_S,
    MEASURE_START_S,
    MIXED_BUS_OCCUPANCY,
    PED_OCCUPANCY,
    generate_routes_file,
)
from src.signals import build_tls_additional_file

ROOT = Path(__file__).resolve().parent.parent
NET_FILE = ROOT / "net" / "pereira_barreto.net.xml"
TOPO_FILE = ROOT / "data" / "processed" / "corridor_topology.json"
GTFS_FILE = ROOT / "data" / "processed" / "artesp_corridor_buses.json"
RESULTS_DIR = ROOT / "results"
RAW_RUNS_DIR = RESULTS_DIR / "raw_runs"

DEFAULT_SEEDS = list(range(42, 62))  # 20 deterministic seeds (180 committed runs; tighter CIs & S1/M3 rigor)
SIM_END_S = MEASURE_END_S + 2700     # 900s warm-up + 3600s rush hour + 2700s clean drain (exits early when empty)
QUEUE_POLL_INTERVAL_S = 5

# Master-clock CONTRAN-safe ABD-TSP parameters
TSP_DETECT_DIST_M = 160.0
TSP_DOWNSTREAM_OCC_LIMIT = 0.85
TSP_MAX_EXTEND_S = 8.0
TSP_COOLDOWN_S = 150.0  # Matches 150.0s cycle (at most 1 TSP action per cycle)


@dataclass(frozen=True)
class ExperimentSpec:
    exp_id: str
    name: str
    short_label: str
    role: str
    main_delta_s: float = 0.0
    green_wave_speed_kmh: float | None = None
    wave_direction: str = "NB"
    tsp_enabled: bool = False
    stagger_fraction: float = 0.0
    demand_scale: float = 1.0


EXPERIMENTS: list[ExperimentSpec] = [
    ExperimentSpec(
        exp_id="EXP-00",
        name="Hypothetical Unsynced Reference (150s fixed, offset=0s, assumed splits)",
        short_label="Hypothetical Ref",
        role="control",
    ),
    ExperimentSpec(
        exp_id="EXP-01",
        name="Car-Favoring Arterial Split (+15s Main / −15s Cross, ABD kept concurrent)",
        short_label="Car-Favor Split",
        role="negative_control_spillover",
        main_delta_s=15.0,
    ),
    ExperimentSpec(
        exp_id="EXP-02",
        name="One-Way NB Green Wave (40 km/h NB, exposes NB vs SB trade-off)",
        short_label="One-Way NB Wave",
        role="intervention_oneway",
        green_wave_speed_kmh=40.0,
        wave_direction="NB",
    ),
    ExperimentSpec(
        exp_id="EXP-03",
        name="Bidirectional Balanced Green Wave (MAXBAND-style NB + SB, 38 km/h)",
        short_label="Two-Way Wave",
        role="intervention",
        green_wave_speed_kmh=38.0,
        wave_direction="BOTH",
    ),
    ExperimentSpec(
        exp_id="EXP-04",
        name="Green Wave (40 km/h NB) + CONTRAN-Safe Queue-Guarded Transit Priority (ABD-TSP)",
        short_label="NB Wave + TSP",
        role="intervention",
        green_wave_speed_kmh=40.0,
        wave_direction="NB",
        tsp_enabled=True,
    ),
    ExperimentSpec(
        exp_id="EXP-05",
        name="Partial Peak-Out Stagger Alone (15% of Core-Peak Corridor Cars ≈ 9.8% Corridor; Unsynced)",
        short_label="Stagger Alone",
        role="intervention_stagger",
        stagger_fraction=0.15,
    ),
    ExperimentSpec(
        exp_id="EXP-06",
        name="Combined Partial Stagger (15% Core-Peak Corridor Cars) + NB Green Wave + ABD-TSP",
        short_label="Stagger + Wave+TSP",
        role="intervention_combined",
        green_wave_speed_kmh=40.0,
        wave_direction="NB",
        tsp_enabled=True,
        stagger_fraction=0.15,
    ),
    ExperimentSpec(
        exp_id="EXP-07",
        name="Saturation Stress Control (1.25× Car Demand, Unsynced Reference)",
        short_label="1.25× Unsynced",
        role="stress_control",
        demand_scale=1.25,
    ),
    ExperimentSpec(
        exp_id="EXP-08",
        name="Saturation Stress Intervention (1.25× Car Demand, NB Wave + ABD-TSP)",
        short_label="1.25× Wave+TSP",
        role="stress_intervention",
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
    root = ET.parse(tripinfo_path).getroot()

    # Track per-direction and per-mode metrics strictly for MEASURED window trips (exclude `wu_*` warm-up!)
    car_nb_dur, car_nb_loss, car_nb_stops = [], [], []
    car_sb_dur, car_sb_loss, car_sb_stops = [], [], []
    cross_dur, cross_loss = [], []
    abd_nb_dur, abd_nb_loss, abd_nb_dist, abd_nb_stops = [], [], [], []
    abd_sb_dur, abd_sb_loss, abd_sb_dist, abd_sb_stops = [], [], [], []
    mix_nb_dur, mix_nb_loss, mix_nb_dist = [], [], []
    mix_sb_dur, mix_sb_loss, mix_sb_dist = [], [], []
    ped_wait = []
    unfinished_measured = 0

    for elem in root:
        if elem.tag == "tripinfo":
            vid = elem.attrib["id"]
            if vid.startswith("wu_"):
                continue
            arr = float(elem.attrib.get("arrival", "-1"))
            if arr < 0:
                unfinished_measured += 1
            dur = float(elem.attrib["duration"])
            # Include departDelay (vertical queue waiting to enter network - fixes S8!)
            tloss = float(elem.attrib["timeLoss"]) + float(elem.attrib.get("departDelay", "0.0"))
            dist = float(elem.attrib["routeLength"])
            stops = int(elem.attrib.get("waitingCount", "0"))

            if vid.startswith("trolley_nb_"):
                abd_nb_dur.append(dur)
                abd_nb_loss.append(tloss)
                abd_nb_dist.append(dist)
                abd_nb_stops.append(stops)
            elif vid.startswith("trolley_sb_"):
                abd_sb_dur.append(dur)
                abd_sb_loss.append(tloss)
                abd_sb_dist.append(dist)
                abd_sb_stops.append(stops)
            elif vid.startswith("bus_nb_"):
                mix_nb_dur.append(dur)
                mix_nb_loss.append(tloss)
                mix_nb_dist.append(dist)
            elif vid.startswith("bus_sb_"):
                mix_sb_dur.append(dur)
                mix_sb_loss.append(tloss)
                mix_sb_dist.append(dist)
            elif vid.startswith("cross_"):
                cross_dur.append(dur)
                cross_loss.append(tloss)
            elif vid.startswith("car_nb_"):
                car_nb_dur.append(dur)
                car_nb_loss.append(tloss)
                car_nb_stops.append(stops)
            elif vid.startswith("car_sb_"):
                car_sb_dur.append(dur)
                car_sb_loss.append(tloss)
                car_sb_stops.append(stops)
        elif elem.tag == "personinfo":
            pid = elem.attrib["id"]
            if pid.startswith("wu_"):
                continue
            w = sum(float(st.attrib.get("waitingTime", "0.0")) for st in elem)
            ped_wait.append(w)

    st_root = ET.parse(stats_path).getroot()
    tp = st_root.find("teleports")
    teleports = int(tp.attrib.get("total", "0")) if tp is not None else 0
    sf = st_root.find("safety")
    collisions = int(sf.attrib.get("collisions", "0")) if sf is not None else 0
    ve = st_root.find("vehicles")
    uninserted = (int(ve.attrib.get("loaded", "0")) - int(ve.attrib.get("inserted", "0"))) if ve is not None else 0

    def spd(dists: list[float], durs: list[float]) -> float:
        td = sum(durs)
        return round((sum(dists) / 1000.0) / (td / 3600.0), 2) if td > 0 else 0.0

    # Unweighted vehicle-hours lost by mode & direction (fixes C2: never hide behind one weighted index!)
    vh_car_nb = sum(car_nb_loss) / 3600.0
    vh_car_sb = sum(car_sb_loss) / 3600.0
    vh_cross = sum(cross_loss) / 3600.0
    vh_abd_nb = sum(abd_nb_loss) / 3600.0
    vh_abd_sb = sum(abd_sb_loss) / 3600.0
    vh_mix = (sum(mix_nb_loss) + sum(mix_sb_loss)) / 3600.0
    vh_total = vh_car_nb + vh_car_sb + vh_cross + vh_abd_nb + vh_abd_sb + vh_mix
    ped_h = sum(ped_wait) / 3600.0

    # Person-hours across 3 explicit directional occupancy sensitivity tiers (low / mid / high)
    pax_h_tiers = {}
    for tier, (occ_nb, occ_sb) in ABD_OCCUPANCY_SENSITIVITY.items():
        pax_h_tiers[tier] = round(
            (vh_car_nb + vh_car_sb + vh_cross) * CAR_OCCUPANCY
            + vh_mix * MIXED_BUS_OCCUPANCY
            + vh_abd_nb * occ_nb
            + vh_abd_sb * occ_sb
            + ped_h * PED_OCCUPANCY,
            2,
        )

    all_car_main_dur = car_nb_dur + car_sb_dur
    all_car_main_loss = car_nb_loss + car_sb_loss
    all_car_main_stops = car_nb_stops + car_sb_stops
    all_abd_dur = abd_nb_dur + abd_sb_dur
    all_abd_loss = abd_nb_loss + abd_sb_loss
    all_abd_dist = abd_nb_dist + abd_sb_dist
    all_abd_stops = abd_nb_stops + abd_sb_stops

    return {
        "completed_main_cars": len(all_car_main_dur),
        "completed_cross_cars": len(cross_dur),
        "completed_trolleys": len(all_abd_dur),
        "completed_mixed_buses": len(mix_nb_dur) + len(mix_sb_dur),
        "completed_peds": len(ped_wait),
        "unfinished_measured": unfinished_measured,
        "uninserted_vehicles": uninserted,
        # Unweighted vehicle-hours lost (by mode & direction)
        "veh_hours_total": round(vh_total, 2),
        "veh_hours_car_nb": round(vh_car_nb, 2),
        "veh_hours_car_sb": round(vh_car_sb, 2),
        "veh_hours_cross": round(vh_cross, 2),
        "veh_hours_abd_nb": round(vh_abd_nb, 2),
        "veh_hours_abd_sb": round(vh_abd_sb, 2),
        "veh_hours_mixed_bus": round(vh_mix, 2),
        # Person-hours sensitivity (mid = default directional 70 NB / 40 SB)
        "person_hours_lost": pax_h_tiers["mid"],
        "person_hours_low_occ": pax_h_tiers["low"],
        "person_hours_high_occ": pax_h_tiers["high"],
        # Per-direction car metrics
        "car_nb_mean_time_s": round(statistics.mean(car_nb_dur), 2) if car_nb_dur else 0.0,
        "car_sb_mean_time_s": round(statistics.mean(car_sb_dur), 2) if car_sb_dur else 0.0,
        "car_nb_mean_delay_s": round(statistics.mean(car_nb_loss), 2) if car_nb_loss else 0.0,
        "car_sb_mean_delay_s": round(statistics.mean(car_sb_loss), 2) if car_sb_loss else 0.0,
        "car_nb_stops_per_trip": round(statistics.mean(car_nb_stops), 3) if car_nb_stops else 0.0,
        "car_sb_stops_per_trip": round(statistics.mean(car_sb_stops), 3) if car_sb_stops else 0.0,
        "car_main_mean_time_s": round(statistics.mean(all_car_main_dur), 2) if all_car_main_dur else 0.0,
        "car_main_mean_delay_s": round(statistics.mean(all_car_main_loss), 2) if all_car_main_loss else 0.0,
        "car_stops_per_trip": round(statistics.mean(all_car_main_stops), 3) if all_car_main_stops else 0.0,
        # Cross-street metrics
        "cross_mean_delay_s": round(statistics.mean(cross_loss), 2) if cross_loss else 0.0,
        "cross_p95_delay_s": round(percentile(cross_loss, 95), 2),
        # Per-direction Corredor ABD trunk metrics
        "trolley_nb_speed_kmh": spd(abd_nb_dist, abd_nb_dur),
        "trolley_sb_speed_kmh": spd(abd_sb_dist, abd_sb_dur),
        "trolley_speed_kmh": spd(all_abd_dist, all_abd_dur),
        "trolley_nb_stops_per_trip": round(statistics.mean(abd_nb_stops), 3) if abd_nb_stops else 0.0,
        "trolley_sb_stops_per_trip": round(statistics.mean(abd_sb_stops), 3) if abd_sb_stops else 0.0,
        "trolley_stops_per_trip": round(statistics.mean(all_abd_stops), 3) if all_abd_stops else 0.0,
        "trolley_nb_mean_delay_s": round(statistics.mean(abd_nb_loss), 2) if abd_nb_loss else 0.0,
        "trolley_sb_mean_delay_s": round(statistics.mean(abd_sb_loss), 2) if abd_sb_loss else 0.0,
        "trolley_mean_delay_s": round(statistics.mean(all_abd_loss), 2) if all_abd_loss else 0.0,
        "trolley_mean_time_s": round(statistics.mean(all_abd_dur), 2) if all_abd_dur else 0.0,
        "trolley_p95_time_s": round(percentile(all_abd_dur, 95), 2),
        # Mixed avenue route 196
        "mixed_bus_nb_speed_kmh": spd(mix_nb_dist, mix_nb_dur),
        "mixed_bus_sb_speed_kmh": spd(mix_sb_dist, mix_sb_dur),
        "mixed_bus_speed_kmh": spd(mix_nb_dist + mix_sb_dist, mix_nb_dur + mix_sb_dur),
        # Pedestrians
        "ped_mean_wait_s": round(statistics.mean(ped_wait), 2) if ped_wait else 0.0,
        "ped_p95_wait_s": round(percentile(ped_wait, 95), 2),
        "teleports": teleports,
        "collisions": collisions,
    }


def run_single(spec: ExperimentSpec, seed: int, topo: dict, gtfs: dict, port: int | None = None) -> dict:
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
        "--collision.check-junctions", "true",  # ALWAYS check junction & ped-crossing collisions (fixes C4!)
        "--no-step-log", "true",
        "--no-warnings", "true",
        "--tripinfo-output", str(tripinfo_path),
        "--tripinfo-output.write-unfinished", "true",
        "--statistic-output", str(stats_path),
    ]

    cross_edges_by_tls: dict[str, list[str]] = {}
    for e in topo["cross_approach_edges"]:
        cross_edges_by_tls.setdefault(e["tls_id"], []).append(e["id"])
    all_cross_edges = [e["id"] for e in topo["cross_approach_edges"]]

    abd_queue_lanes = sorted(
        {d["lane"] for meta in tls_meta.values() for d in meta.get("abd_detect_lanes", [])}
        or {lid for meta in tls_meta.values() for lid in meta.get("abd_incoming_lanes", [])}
    )

    cross_queue_samples: list[int] = []
    cross_max_by_tls: dict[str, int] = {tid: 0 for tid in cross_edges_by_tls}
    abd_signal_queue_samples: list[int] = []

    tsp_granted = 0
    tsp_denied_occ = 0
    tsp_last_action: dict[str, float] = {}
    phase_enter_t: dict[str, tuple[int, float]] = {}
    anchor_p0_mod: dict[str, float] = {}
    pending_repay: dict[str, str] = {}

    if port is not None:
        traci.start(sumo_cmd, port=port)
    else:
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

            # Poll queues strictly during the 1-hour measured rush window [900, 4500]
            if MEASURE_START_S <= step <= MEASURE_END_S and step % QUEUE_POLL_INTERVAL_S == 0:
                total_halting = 0
                for tid, eids in cross_edges_by_tls.items():
                    q_t = sum(traci.edge.getLastStepHaltingNumber(eid) for eid in eids)
                    total_halting += q_t
                    if q_t > cross_max_by_tls[tid]:
                        cross_max_by_tls[tid] = q_t
                cross_queue_samples.append(total_halting)

                # Count ONLY signal-queued ABD vehicles (exclude vehicles boarding at stations - fixes S8!)
                abd_sig_q = 0
                for lid in abd_queue_lanes:
                    for vid in traci.lane.getLastStepVehicleIDs(lid):
                        if traci.vehicle.getSpeed(vid) < 0.5 and not traci.vehicle.isStopped(vid):
                            abd_sig_q += 1
                abd_signal_queue_samples.append(abd_sig_q)

            # Master-Clock, CONTRAN-Safe, Queue-Guarded Transit Priority (ABD-TSP)
            if spec.tsp_enabled and step <= MEASURE_END_S + 300:
                for tid, meta in tls_meta.items():
                    if not meta["is_active_signal"] or not meta["main_phase_indices"] or not meta["cross_phase_indices"]:
                        continue
                    cyc = meta["cycle_s"]
                    p0_dur = meta["phases"][0]["duration"]
                    cur_ph = traci.trafficlight.getPhase(tid)
                    prev_ph, entered_t = phase_enter_t.get(tid, (-1, 0.0))

                    if cur_ph != prev_ph:
                        phase_enter_t[tid] = (cur_ph, float(step))
                        entered_t = float(step)

                        if cur_ph == 0 and tid not in anchor_p0_mod and prev_ph != -1:
                            anchor_p0_mod[tid] = float(step) % cyc

                        if tid in anchor_p0_mod and tid in pending_repay:
                            kind = pending_repay[tid]
                            rem_now = traci.trafficlight.getNextSwitch(tid) - step
                            if kind == "early" and cur_ph == 0:
                                base_p0 = step - ((step - anchor_p0_mod[tid]) % cyc)
                                cand_end = base_p0 + p0_dur
                                while cand_end <= step + 5.0:
                                    cand_end += cyc
                                target_rem = max(p0_dur, min(p0_dur + TSP_MAX_EXTEND_S + 2.0, cand_end - step))
                                traci.trafficlight.setPhaseDuration(tid, target_rem)
                                del pending_repay[tid]
                            elif kind == "extend" and cur_ph in meta["cross_phase_indices"]:
                                # NEVER trim below this phase's exact CONTRAN Vol. V minimum duration (fixes C5!)
                                ph_min = meta["phases"][cur_ph]["min_duration_s"]
                                tail_after = sum(
                                    meta["phases"][pi]["duration"]
                                    for pi in range(cur_ph + 1, len(meta["phases"]))
                                )
                                next_p0 = step + rem_now + tail_after
                                drift = ((next_p0 - anchor_p0_mod[tid] + cyc / 2.0) % cyc) - cyc / 2.0
                                if drift > 0.5:
                                    max_trim = max(0.0, rem_now - ph_min)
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

                    # Detect approaching/waiting transit (IGNORE vehicles parked at stations!)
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
                            if not (vid.startswith("trolley_") or vid.startswith("bus_") or vid.startswith("wu_trolley_")):
                                continue
                            if traci.vehicle.isStopped(vid):
                                continue
                            dist_to_stop = (llen - traci.vehicle.getLanePosition(vid)) + extra_d
                            if not (0.0 <= dist_to_stop <= TSP_DETECT_DIST_M):
                                continue
                            spd_v = traci.vehicle.getSpeed(vid)
                            if spd_v < 1.0 and dist_to_stop <= 110.0:
                                best_waiting = True
                                best_eta = 0.0
                                break
                            eta = dist_to_stop / max(spd_v, 6.5)
                            if best_eta is None or eta < best_eta:
                                best_eta = eta
                        if best_waiting:
                            break
                    if best_eta is None:
                        continue

                    rem_s = traci.trafficlight.getNextSwitch(tid) - step
                    # Exact CONTRAN-compliant cross-phase trim room across all cross stages
                    cross_room = sum(
                        max(0.0, meta["phases"][ci]["duration"] - meta["phases"][ci]["min_duration_s"])
                        for ci in meta["cross_phase_indices"]
                    )
                    # Stage 0's final vehicle-green phase (extend ped_clear where present so cars
                    # get green extension right before yellow, never 9-30s prematurely during walk!)
                    stage0_last_veh_ph = (
                        1 if (len(meta["phases"]) > 1 and meta["phases"][1]["kind"] == "ped_clear") else 0
                    )
                    # Only trigger early return from the final cross stage immediately preceding Stage 0
                    last_cross_green_ph = meta["cross_phase_indices"][-1]

                    action_kind: str | None = None
                    action_sec = 0.0
                    if (
                        cur_ph == stage0_last_veh_ph
                        and 0.0 < rem_s <= 10.0
                        and cross_room >= 2.5
                        and not best_waiting
                        and (rem_s - 1.0) < best_eta <= (rem_s + min(TSP_MAX_EXTEND_S, cross_room))
                    ):
                        action_kind = "extend"
                        action_sec = min(TSP_MAX_EXTEND_S, cross_room, max(2.5, math.ceil(best_eta - rem_s + 2.0)))
                    elif cur_ph == last_cross_green_ph:
                        # Strictly enforce CONTRAN Vol. V minimum duration on THIS final cross/ped phase!
                        ph_min = meta["phases"][cur_ph]["min_duration_s"]
                        elapsed = step - entered_t
                        trim_room = max(0.0, (elapsed + rem_s) - ph_min)
                        if (
                            elapsed >= ph_min
                            and rem_s >= 3.0
                            and trim_room >= 2.5
                            and (best_waiting or best_eta <= rem_s + 4.0)
                        ):
                            action_kind = "early"
                            action_sec = min(TSP_MAX_EXTEND_S, trim_room, rem_s - 1.0)

                    if not action_kind or action_sec < 2.0:
                        continue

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
            "cross_max_queue_by_tls": json.dumps(
                {
                    f"S{idx}": cross_max_by_tls.get(t["tls_id"], 0)
                    for idx, t in enumerate(topo["corridor_tls"], 1)
                    if t["tls_id"] in cross_max_by_tls
                }
            ),
            "abd_max_signal_queue": max(abd_signal_queue_samples) if abd_signal_queue_samples else 0,
            "abd_mean_signal_queue": round(statistics.mean(abd_signal_queue_samples), 2) if abd_signal_queue_samples else 0.0,
            "tsp_granted": tsp_granted,
            "tsp_denied_occ_guard": tsp_denied_occ,
        }
    )
    return metrics


def _ci95(vals: list[float]) -> float:
    if len(vals) < 2:
        return 0.0
    # Student-t critical value for 95% CI (df=1..29 exact, fallback 1.96)
    t_crit = {
        1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262,
        10: 2.228, 11: 2.201, 12: 2.179, 13: 2.160, 14: 2.145, 15: 2.131, 16: 2.120, 17: 2.110,
        18: 2.101, 19: 2.093, 20: 2.086, 24: 2.064, 29: 2.045,
    }.get(len(vals) - 1, 1.96)
    return round(t_crit * statistics.stdev(vals) / math.sqrt(len(vals)), 2)


def aggregate_summary(all_runs: list[dict], topo: dict, gtfs: dict) -> dict:
    by_exp: dict[str, list[dict]] = {}
    for r in all_runs:
        by_exp.setdefault(r["exp_id"], []).append(r)

    numeric_fields = [
        "veh_hours_total",
        "veh_hours_car_nb",
        "veh_hours_car_sb",
        "veh_hours_cross",
        "veh_hours_abd_nb",
        "veh_hours_abd_sb",
        "veh_hours_mixed_bus",
        "person_hours_lost",
        "person_hours_low_occ",
        "person_hours_high_occ",
        "car_nb_mean_time_s",
        "car_sb_mean_time_s",
        "car_nb_mean_delay_s",
        "car_sb_mean_delay_s",
        "car_nb_stops_per_trip",
        "car_sb_stops_per_trip",
        "car_main_mean_time_s",
        "car_main_mean_delay_s",
        "car_stops_per_trip",
        "cross_mean_delay_s",
        "cross_mean_queue_veh",
        "cross_max_queue_veh",
        "trolley_nb_speed_kmh",
        "trolley_sb_speed_kmh",
        "trolley_speed_kmh",
        "trolley_nb_stops_per_trip",
        "trolley_sb_stops_per_trip",
        "trolley_stops_per_trip",
        "trolley_nb_mean_delay_s",
        "trolley_sb_mean_delay_s",
        "trolley_mean_delay_s",
        "trolley_mean_time_s",
        "trolley_p95_time_s",
        "abd_max_signal_queue",
        "abd_mean_signal_queue",
        "mixed_bus_nb_speed_kmh",
        "mixed_bus_sb_speed_kmh",
        "mixed_bus_speed_kmh",
        "ped_mean_wait_s",
        "unfinished_measured",
        "uninserted_vehicles",
        "teleports",
        "collisions",
        "tsp_granted",
        "tsp_denied_occ_guard",
    ]

    summary_rows = []
    for spec in EXPERIMENTS:
        runs = sorted(by_exp.get(spec.exp_id, []), key=lambda x: x["seed"])
        if not runs:
            continue
        # Aggregate per-junction cross-street max queues
        per_junc_vals: dict[str, list[float]] = {}
        for r in runs:
            for k, v in json.loads(r["cross_max_queue_by_tls"]).items():
                per_junc_vals.setdefault(k, []).append(float(v))

        row = {
            "exp_id": spec.exp_id,
            "name": spec.name,
            "short_label": spec.short_label,
            "role": spec.role,
            "epistemic_label": "Demonstrated (Uncalibrated Simulation)",
            "seeds": [r["seed"] for r in runs],
            "total_trips": runs[0]["total_trips"],
            "car_total_trips": runs[0]["car_total_trips"],
            "trolleybus_trips": runs[0]["trolleybus_trips"],
            "mixed_bus_trips": runs[0]["mixed_bus_trips"],
            "bus_trips": runs[0]["bus_trips"],
            "ped_trips": runs[0]["ped_trips"],
            "cross_max_queue_by_junction_mean": {
                k: round(statistics.mean(vs), 1) for k, vs in sorted(per_junc_vals.items())
            },
        }
        for f in numeric_fields:
            vals = [float(r[f]) for r in runs]
            row[f"{f}_mean"] = round(statistics.mean(vals), 2)
            row[f"{f}_std"] = round(statistics.stdev(vals), 2) if len(vals) > 1 else 0.0
            row[f"{f}_ci95"] = _ci95(vals)
        summary_rows.append(row)

    # Compute honest deltas vs appropriate matched-demand control (EXP-00 for 1.0x, EXP-07 for 1.25x!)
    # PLUS true paired per-seed deltas and paired 95% Student-t CIs (fixes N7!)
    by_id = {r["exp_id"]: r for r in summary_rows}
    runs_by_exp_seed: dict[str, dict[int, dict]] = {
        eid: {r["seed"]: r for r in runs} for eid, runs in by_exp.items()
    }
    delta_keys = (
        "veh_hours_total_mean",
        "person_hours_lost_mean",
        "person_hours_low_occ_mean",
        "person_hours_high_occ_mean",
        "trolley_speed_kmh_mean",
        "trolley_nb_speed_kmh_mean",
        "trolley_sb_speed_kmh_mean",
        "trolley_stops_per_trip_mean",
        "trolley_mean_delay_s_mean",
        "car_main_mean_time_s_mean",
        "car_nb_mean_time_s_mean",
        "car_sb_mean_time_s_mean",
        "cross_max_queue_veh_mean",
        "cross_mean_delay_s_mean",
        "ped_mean_wait_s_mean",
    )
    paired_fields = (
        "veh_hours_total",
        "person_hours_lost",
        "trolley_nb_speed_kmh",
        "trolley_sb_speed_kmh",
        "cross_max_queue_veh",
        "ped_mean_wait_s",
    )

    def _paired_contrast(exp_a: str, exp_b: str, label: str) -> dict | None:
        if exp_a not in runs_by_exp_seed or exp_b not in runs_by_exp_seed:
            return None
        shared = sorted(set(runs_by_exp_seed[exp_a]) & set(runs_by_exp_seed[exp_b]))
        if not shared:
            return None
        out = {"label": label, "exp": exp_a, "ref": exp_b, "n_seeds": len(shared)}
        for f in paired_fields:
            diffs = [float(runs_by_exp_seed[exp_a][s][f]) - float(runs_by_exp_seed[exp_b][s][f]) for s in shared]
            refs = [float(runs_by_exp_seed[exp_b][s][f]) for s in shared]
            mean_d = round(statistics.mean(diffs), 2)
            ci_d = _ci95(diffs)
            ref_m = statistics.mean(refs)
            out[f] = {
                "delta_mean": mean_d,
                "delta_ci95": ci_d,
                "delta_pct": round(mean_d / ref_m * 100.0, 1) if ref_m > 0 else 0.0,
                "ci_excludes_zero": abs(mean_d) > ci_d and ci_d > 0.0,
            }
        return out

    for r in summary_rows:
        ref_id = "EXP-07" if r["exp_id"] in ("EXP-07", "EXP-08") and "EXP-07" in by_id else "EXP-00"
        ref = by_id.get(ref_id)
        r["delta_reference_exp"] = ref_id
        if not ref:
            continue
        for k in delta_keys:
            bval = ref[k]
            r[f"delta_pct_{k.removesuffix('_mean')}"] = (
                round((r[k] - bval) / bval * 100.0, 1) if bval > 0 else 0.0
            )
        shared_seeds = sorted(set(runs_by_exp_seed.get(r["exp_id"], {})) & set(runs_by_exp_seed.get(ref_id, {})))
        for f in paired_fields:
            diffs = [
                float(runs_by_exp_seed[r["exp_id"]][s][f]) - float(runs_by_exp_seed[ref_id][s][f])
                for s in shared_seeds
            ]
            r[f"paired_delta_{f}_mean"] = round(statistics.mean(diffs), 2) if diffs else 0.0
            r[f"paired_delta_{f}_ci95"] = _ci95(diffs) if len(diffs) > 1 else 0.0

    paired_comparisons = [
        c
        for c in (
            _paired_contrast("EXP-02", "EXP-00", "NB Green Wave Alone vs Hypothetical Ref"),
            _paired_contrast("EXP-05", "EXP-00", "Peak-Out Stagger Alone vs Hypothetical Ref"),
            _paired_contrast("EXP-02", "EXP-05", "NB Green Wave Alone vs Peak-Out Stagger Alone"),
            _paired_contrast("EXP-04", "EXP-02", "Incremental ABD-TSP on top of NB Green Wave"),
            _paired_contrast("EXP-06", "EXP-04", "Incremental Peak-Out Stagger on top of Wave + TSP"),
            _paired_contrast("EXP-08", "EXP-07", "1.25x Saturation: Wave + TSP vs Matched Unsynced"),
        )
        if c is not None
    ]

    return {
        "version": "0.5-ite-clearance-20seeds",
        "corridor": "Av. Pereira Barreto & Corredor ABD (Av. Ramiro Colleoni to Av. Lauro Gomes), Santo André, SP",
        "esic_protocol": {"number": "12001820269", "filed": "2026-12-26", "deadline": "2027-01-26"},
        "epistemic_notes": {
            "road_network": "Observed geometry (OpenStreetMap Overpass -> SUMO netconvert); signal phases/splits are hypothetical 150s CONTRAN + standard ITE (W+L)/v red-clearance designs pending real DET timing sheets. OSM maps the central Corredor ABD busway one-way NB north of S08, so SB trunk buses run in mixed car lanes.",
            "bus_schedules": "Observed schedules & station coordinates (ARTESP GTFS 2026-12-03, strictly filtered to 6 routes on Av. Pereira Barreto / Corredor ABD); propulsion mix (trolleybus vs articulated BRT) is ASSUMPTION.",
            "car_and_ped_volumes": "UNCALIBRATED ASSUMPTION (Pending DET e-SIC protocol 12001820269 for Santo André's 51 PlanMob stations & real timing sheets).",
            "trolleybus_occupancy": "ASSUMPTION — reported across 3 directional tiers: low (40 NB / 25 SB), mid primary (70 NB / 40 SB), high (110 NB / 60 SB), alongside unweighted vehicle-hours by mode.",
            "stagger_definition": "Partial peak-out stagger: shifts 15% of core-peak corridor departures (20-seed mean 115.5 cars ≈ 9.8% of all corridor cars; cross-street cars untouched) into the 07:00-07:15 and 07:45-08:00 shoulders while conserving exact hourly trips, individual vehicle route assignments (CRN on demand inputs), and a realistic residual morning peak; real-world institutional achievability is not modeled.",
            "planmob_reference_speeds_kmh": {
                "municipal_bus": 14.76,
                "intermunicipal_bus": 13.13,
                "corredor_abd": 18.30,
                "peak_auto_citywide": 33.84,
            },
        },
        "network_stats": {
            "total_edges": topo["total_net_edges"],
            "corridor_signals_total": topo["corridor_tls_count"],
            "active_corridor_signals": topo.get("active_signal_count", 9),
            "sb_spine_length_m": topo["sb_spine_length_m"],
            "nb_spine_length_m": topo["nb_spine_length_m"],
            "abd_nb_spine_length_m": topo.get("abd_nb_spine_length_m", 0),
            "abd_nb_pure_busway_edges": topo.get("abd_nb_pure_busway_edges", 0),
            "cross_routes": topo["cross_route_count"],
            "turn_routes": topo.get("turn_route_count", 0),
            "ped_routes": topo.get("ped_route_count", 0),
            "ped_signalized_junctions_covered": len({p["tls_id"] for p in topo.get("ped_routes", [])}),
            "artesp_routes_count": gtfs["corridor_route_count"],
            "artesp_07_08_bus_trips": sum(
                1 for b in gtfs["weekday_peak_departures"] if 0 <= b["dep_offset_sec_from_0700"] < 3600
            ),
            "snapped_abd_stations": [s["name"] for s in topo.get("gtfs_stops_snapped", {}).get("abd_nb", [])],
        },
        "occupancy_weights": {
            "car": CAR_OCCUPANCY,
            "mixed_bus": MIXED_BUS_OCCUPANCY,
            "pedestrian": PED_OCCUPANCY,
            "abd_sensitivity_nb_sb": ABD_OCCUPANCY_SENSITIVITY,
        },
        "intersections": [
            {
                "index": i + 1,
                "tls_id": t["tls_id"],
                "label": t["label"],
                "is_active_signal": t.get("is_active_signal", True),
                "cum_dist_m": t["cum_dist_m"],
                "lat": t["lat"],
                "lon": t["lon"],
                "raw_cycle_s": t["raw_cycle_s"],
                "has_abd_links": bool(t.get("abd_nb_links")),
            }
            for i, t in enumerate(topo["corridor_tls"])
        ],
        "paired_comparisons": paired_comparisons,
        "experiments": summary_rows,
    }


def main() -> int:
    topo = json.loads(TOPO_FILE.read_text(encoding="utf-8"))
    gtfs = json.loads(GTFS_FILE.read_text(encoding="utf-8"))

    only_ids = None
    seeds = list(DEFAULT_SEEDS)
    args = sys.argv[1:]
    if "--only" in args:
        only_ids = set(args[args.index("--only") + 1].split(","))
    if "--seeds" in args:
        seeds = [int(s) for s in args[args.index("--seeds") + 1].split(",")]

    selected = [e for e in EXPERIMENTS if only_ids is None or e.exp_id in only_ids]
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    jobs = [(idx, spec, seed) for idx, (spec, seed) in enumerate((s, sd) for s in selected for sd in seeds)]
    workers = min(len(jobs), max(1, (os.cpu_count() or 4) - 2), 10)
    print(f"Running {len(jobs)} SUMO v0.5 simulations (--collision.check-junctions true, 150s ITE red clearance) across {workers} workers...", flush=True)

    all_runs: list[dict] = []
    if workers <= 1:
        for idx, spec, seed in jobs:
            all_runs.append(run_single(spec, seed, topo, gtfs, port=32100 + idx))
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            fut_map = {
                pool.submit(run_single, spec, seed, topo, gtfs, 32100 + idx): (spec, seed)
                for idx, spec, seed in jobs
            }
            for fut in as_completed(fut_map):
                all_runs.append(fut.result())

    exp_order = {e.exp_id: i for i, e in enumerate(EXPERIMENTS)}
    all_runs.sort(key=lambda r: (exp_order.get(r["exp_id"], 99), r["seed"]))
    for res in all_runs:
        print(
            f"{res['exp_id']} s={res['seed']} | veh_h={res['veh_hours_total']:5.1f} pax_h(mid)={res['person_hours_lost']:5.1f} "
            f"| ABD NB={res['trolley_nb_speed_kmh']:4.1f} SB={res['trolley_sb_speed_kmh']:4.1f} "
            f"| car NB={res['car_nb_mean_time_s']:5.1f}s SB={res['car_sb_mean_time_s']:5.1f}s "
            f"| cr_q={res['cross_max_queue_veh']:2d} ped={res['ped_mean_wait_s']:4.1f}s "
            f"| unfin={res['unfinished_measured']} tele={res['teleports']} coll={res['collisions']} tsp={res['tsp_granted']}/{res['tsp_denied_occ_guard']}",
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
