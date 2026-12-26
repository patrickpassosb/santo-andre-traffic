"""
Automated contract and physics tests for the Santo André Av. Pereira Barreto SUMO simulation.
Run via: uv run pytest -q
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

from src.demand import generate_routes_file
from src.signals import CYCLE_S, build_clean_cycle_phases

ROOT = Path(__file__).resolve().parent.parent


def test_real_osm_and_gtfs_data_present():
    osm = ROOT / "data" / "raw" / "pereira_barreto.osm"
    topo_path = ROOT / "data" / "processed" / "corridor_topology.json"
    gtfs_path = ROOT / "data" / "processed" / "artesp_corridor_buses.json"
    net_path = ROOT / "net" / "pereira_barreto.net.xml"

    assert osm.exists() and osm.stat().st_size > 500_000, "Missing or truncated real OSM XML"
    assert net_path.exists() and net_path.stat().st_size > 1_000_000, "Missing or truncated SUMO .net.xml"
    assert topo_path.exists() and gtfs_path.exists()

    topo = json.loads(topo_path.read_text(encoding="utf-8"))
    gtfs = json.loads(gtfs_path.read_text(encoding="utf-8"))

    assert topo["corridor_tls_count"] >= 8
    assert 2000.0 <= topo["sb_spine_length_m"] <= 2600.0
    assert 2000.0 <= topo["nb_spine_length_m"] <= 2600.0
    assert topo["abd_nb_pure_busway_edges"] >= 20, "Missing continuous pure Corredor ABD busway spine"
    assert len(topo["abd_nb_spine_edges"]) == topo["abd_nb_pure_busway_edges"], "ABD NB spine must stay 100% on pure Corredor ABD busway"
    assert topo["cross_route_count"] >= 10
    assert topo["ped_route_count"] >= 6

    abd_sig_count = sum(
        1
        for t in topo["corridor_tls"]
        if (set(t.get("abd_nb_links", [])) | set(t.get("abd_sb_links", [])))
        - (set(t.get("nb_thru_links", [])) | set(t.get("sb_thru_links", [])))
    )
    assert abd_sig_count >= 6, f"Expected >= 6 dedicated Corredor ABD median signals, got {abd_sig_count}"

    assert gtfs["epistemic_label"] == "Observed"
    assert gtfs["corridor_route_count"] >= 5
    assert gtfs["weekday_0700_0900_trips"] >= 100


def test_signal_plans_exact_90s_cycle_and_safe_transitions():
    topo = json.loads((ROOT / "data" / "processed" / "corridor_topology.json").read_text(encoding="utf-8"))
    for tls in topo["corridor_tls"]:
        for delta, deprio in ((0.0, False), (15.0, True)):
            phases = build_clean_cycle_phases(
                tls, target_cycle_s=CYCLE_S, main_delta_s=delta, deprioritize_abd=deprio
            )
            total = round(sum(p["duration"] for p in phases), 1)
            assert abs(total - CYCLE_S) <= 0.1, f"{tls['tls_id']} cycle={total} != {CYCLE_S}"
            if len(phases) > 1:
                # Every green phase must be immediately followed by a yellow phase then all-red
                for idx, p in enumerate(phases):
                    if p["kind"] in ("main", "cross", "abd_starved"):
                        assert phases[(idx + 1) % len(phases)]["kind"] == "yellow"
                        assert phases[(idx + 2) % len(phases)]["kind"] == "allred"


def test_stagger_preserves_exact_trip_counts(tmp_path):
    topo = json.loads((ROOT / "data" / "processed" / "corridor_topology.json").read_text(encoding="utf-8"))
    gtfs = json.loads((ROOT / "data" / "processed" / "artesp_corridor_buses.json").read_text(encoding="utf-8"))

    m0 = generate_routes_file(topo, gtfs, tmp_path / "base.rou.xml", seed=42, demand_scale=1.0, stagger_fraction=0.0)
    m4 = generate_routes_file(topo, gtfs, tmp_path / "stag.rou.xml", seed=42, demand_scale=1.0, stagger_fraction=0.15)
    m5 = generate_routes_file(topo, gtfs, tmp_path / "stress.rou.xml", seed=42, demand_scale=1.25, stagger_fraction=0.0)

    assert m0["total_trips"] == m4["total_trips"]
    assert m0["car_total_trips"] == m4["car_total_trips"]
    assert m0["trolleybus_trips"] == m4["trolleybus_trips"] and m0["trolleybus_trips"] >= 70
    assert m0["mixed_bus_trips"] == m4["mixed_bus_trips"] and m0["mixed_bus_trips"] >= 10
    assert m0["bus_trips"] == m4["bus_trips"]
    assert m0["ped_trips"] == m4["ped_trips"]
    assert m5["car_total_trips"] > m0["car_total_trips"]


def test_experiment_results_integrity_and_scientific_assertions():
    summary_path = ROOT / "results" / "summary.json"
    runs_path = ROOT / "results" / "runs.csv"
    assert summary_path.exists(), "Run `uv run python -m src.run_experiments` first"
    assert runs_path.exists(), "Missing results/runs.csv"

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    runs = list(csv.DictReader(runs_path.open(encoding="utf-8")))

    # Explicit epistemic assumption tagging
    assert "ASSUMPTION" in summary["epistemic_notes"]["car_and_ped_volumes"]
    assert "e-SIC" in summary["epistemic_notes"]["car_and_ped_volumes"]
    assert "ASSUMPTION" in summary["epistemic_notes"]["trolleybus_occupancy"]

    by_id = {e["exp_id"]: e for e in summary["experiments"]}
    expected_ids = ["EXP-00", "EXP-01", "EXP-02", "EXP-03", "EXP-04", "EXP-05"]
    assert list(by_id.keys()) == expected_ids

    # >= 3 seeds per experiment
    for eid in expected_ids:
        assert len(by_id[eid]["seeds"]) >= 3, f"{eid} must have >= 3 seeds"
    assert len(runs) >= 18

    # Identical trip counts across EXP-00..EXP-04; EXP-05 scales car demand to 1.25x
    base_trips = by_id["EXP-00"]["total_trips"]
    for eid in ("EXP-01", "EXP-02", "EXP-03", "EXP-04"):
        assert by_id[eid]["total_trips"] == base_trips, f"Trip count mismatch in {eid}"
        assert by_id[eid]["trolleybus_trips"] == by_id["EXP-00"]["trolleybus_trips"]
    assert by_id["EXP-05"]["car_total_trips"] == int(round(by_id["EXP-00"]["car_total_trips"] * 1.25))

    # Zero SUMO teleports and zero collisions across all valid runs (EXP-00..04)
    for row in runs:
        assert int(row["collisions"]) == 0, f"Collision in {row['exp_id']} seed={row['seed']}"
        if row["exp_id"] in ("EXP-00", "EXP-01", "EXP-02", "EXP-03", "EXP-04"):
            assert int(row["teleports"]) == 0, f"Unexpected teleport in {row['exp_id']} seed={row['seed']}"

    # Negative control EXP-01 (Car-Only Steal) MUST worsen cross-streets, pedestrians, AND Corredor ABD trolleybuses
    e0, e1 = by_id["EXP-00"], by_id["EXP-01"]
    assert e1["cross_max_queue_veh_mean"] > e0["cross_max_queue_veh_mean"] * 1.25, "EXP-01 must spike cross-street max queue"
    assert e1["cross_mean_delay_s_mean"] > e0["cross_mean_delay_s_mean"] * 1.35, "EXP-01 must spike cross-street delay"
    assert e1["ped_mean_wait_s_mean"] > e0["ped_mean_wait_s_mean"] * 1.20, "EXP-01 must worsen pedestrian wait"
    assert e1["trolley_speed_kmh_mean"] < e0["trolley_speed_kmh_mean"] * 0.90, "EXP-01 must degrade trolleybus speed"
    assert e1["trolley_nb_speed_kmh_mean"] < e0["trolley_nb_speed_kmh_mean"] * 0.80, "EXP-01 must severely degrade NB Corredor ABD speed"
    assert e1["trolley_stops_per_trip_mean"] > e0["trolley_stops_per_trip_mean"] * 1.15, "EXP-01 must spike trolleybus stops"
    assert e1["abd_max_halting_trolleys_mean"] > e0["abd_max_halting_trolleys_mean"], "EXP-01 must increase ABD median queues"

    # Coordinated Green Wave (EXP-02), GW + ABD-TSP (EXP-03), and Stagger + TSP (EXP-04) improve BOTH total person-hours AND trolleybus efficiency without cross spillover
    e2, e3, e4, e5 = by_id["EXP-02"], by_id["EXP-03"], by_id["EXP-04"], by_id["EXP-05"]
    assert e2["person_hours_lost_mean"] < e0["person_hours_lost_mean"]
    assert e3["person_hours_lost_mean"] < e2["person_hours_lost_mean"]
    assert e4["person_hours_lost_mean"] < e3["person_hours_lost_mean"]
    for ex in (e2, e3, e4):
        assert ex["trolley_speed_kmh_mean"] > e0["trolley_speed_kmh_mean"] * 1.05, f"{ex['exp_id']} must improve trolleybus speed"
        assert ex["trolley_stops_per_trip_mean"] < e0["trolley_stops_per_trip_mean"] * 0.80, f"{ex['exp_id']} must cut trolleybus stops"
        assert ex["trolley_mean_delay_s_mean"] < e0["trolley_mean_delay_s_mean"] * 0.80, f"{ex['exp_id']} must cut trolleybus delay"
        assert ex["cross_max_queue_veh_mean"] <= e0["cross_max_queue_veh_mean"], f"{ex['exp_id']} must not worsen cross-street max queue"
    assert e3["trolley_speed_kmh_mean"] > e2["trolley_speed_kmh_mean"]
    assert e3["tsp_granted_mean"] > 50
    assert e3["tsp_denied_occ_guard_mean"] > 0

    # Saturation stress test EXP-05 proves the car physics ceiling while proving segregated Corredor ABD NB stays insulated
    assert e5["person_hours_lost_mean"] > e3["person_hours_lost_mean"] * 1.40
    assert e5["trolley_nb_speed_kmh_mean"] > e0["trolley_nb_speed_kmh_mean"], "Segregated NB Corredor ABD must remain insulated under 1.25x car surge"
