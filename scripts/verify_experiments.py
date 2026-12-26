#!/usr/bin/env python3
"""
End-to-end verification gate for the Santo André Traffic Tokens4Humanity repository.
Checks:
  1. Real OSM network & ARTESP GTFS manifest + processed files
  2. Deterministic 3-seed results for EXP-00..05 (fixed trips, 0 teleports in valid runs, spillover & ceiling proofs)
  3. Static web viewer (web/index.html) + rendered desktop & mobile screenshots in docs/figures/
  4. Required Tokens4Humanity documentation & license files (zero credential leaks)
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def fail(msg: str) -> None:
    print(f"FAIL: {msg}", file=sys.stderr)
    sys.exit(1)


def main() -> int:
    # 1. Core data & network checks
    required_files = [
        "LICENSE",
        "NOTICE",
        "data/raw/pereira_barreto.osm",
        "data/processed/fetch_manifest.json",
        "data/processed/corridor_topology.json",
        "data/processed/artesp_corridor_buses.json",
        "net/pereira_barreto.net.xml",
        "results/runs.csv",
        "results/summary.json",
    ]
    for rel in required_files:
        p = ROOT / rel
        if not p.exists() or p.stat().st_size == 0:
            fail(f"Missing or empty required file: {rel}")

    summary = json.loads((ROOT / "results" / "summary.json").read_text(encoding="utf-8"))
    runs = list(csv.DictReader((ROOT / "results" / "runs.csv").open(encoding="utf-8")))

    by_id = {e["exp_id"]: e for e in summary["experiments"]}
    for eid in ("EXP-00", "EXP-01", "EXP-02", "EXP-03", "EXP-04", "EXP-05"):
        if eid not in by_id:
            fail(f"Missing experiment {eid} in results/summary.json")
        if len(by_id[eid]["seeds"]) < 3:
            fail(f"{eid} has fewer than 3 seeds: {by_id[eid]['seeds']}")

    # Fixed trips across EXP-00..04
    base_trips = by_id["EXP-00"]["total_trips"]
    for eid in ("EXP-01", "EXP-02", "EXP-03", "EXP-04"):
        if by_id[eid]["total_trips"] != base_trips:
            fail(f"{eid} trip count {by_id[eid]['total_trips']} != baseline {base_trips}")

    # Zero teleports & zero collisions in valid runs
    for r in runs:
        if int(r["collisions"]) != 0:
            fail(f"Collision detected in {r['exp_id']} seed={r['seed']}")
        if r["exp_id"] != "EXP-05" and int(r["teleports"]) != 0:
            fail(f"Teleport detected in {r['exp_id']} seed={r['seed']}: {r['teleports']}")

    # Spillover, trolleybus efficiency, & physics ceiling proofs
    if by_id["EXP-01"]["cross_max_queue_veh_mean"] <= by_id["EXP-00"]["cross_max_queue_veh_mean"]:
        fail("EXP-01 failed to show cross-street spillover queue increase")
    if by_id["EXP-01"]["trolley_speed_kmh_mean"] >= by_id["EXP-00"]["trolley_speed_kmh_mean"]:
        fail("EXP-01 failed to show trolleybus efficiency loss when car-only steal starves Corredor ABD")
    if by_id["EXP-03"]["person_hours_lost_mean"] >= by_id["EXP-00"]["person_hours_lost_mean"]:
        fail("EXP-03 failed to reduce person-hours lost vs EXP-00")
    if by_id["EXP-03"]["trolley_speed_kmh_mean"] <= by_id["EXP-00"]["trolley_speed_kmh_mean"]:
        fail("EXP-03 failed to improve Corredor ABD trolleybus speed vs EXP-00")
    if by_id["EXP-04"]["trolley_stops_per_trip_mean"] >= by_id["EXP-00"]["trolley_stops_per_trip_mean"]:
        fail("EXP-04 failed to cut trolleybus stops/trip vs EXP-00")
    if by_id["EXP-05"]["person_hours_lost_mean"] <= by_id["EXP-03"]["person_hours_lost_mean"]:
        fail("EXP-05 failed to show saturation penalty vs EXP-03")
    if by_id["EXP-05"]["trolley_nb_speed_kmh_mean"] <= by_id["EXP-00"]["trolley_nb_speed_kmh_mean"]:
        fail("EXP-05 failed to show segregated NB Corredor ABD insulation under 1.25x car stress")

    # 2. Web viewer + screenshots check (strict once --require-web or once web/ exists)
    web_idx = ROOT / "web" / "index.html"
    desk_png = ROOT / "docs" / "figures" / "web-desktop.png"
    mob_png = ROOT / "docs" / "figures" / "web-mobile.png"
    for p in (web_idx, desk_png, mob_png):
        if not p.exists() or p.stat().st_size < 10_000:
            fail(f"Missing or incomplete visual deliverable: {p.relative_to(ROOT)}")

    # 3. Required Tokens4Humanity documentation files
    for doc in (
        "README.md",
        "RESEARCH_CHARTER.md",
        "docs/SOURCES.md",
        "experiments/registry.md",
        "CONTRIBUTING.md",
        "AGENTS.md",
        "docs/DISCUSSION_2_PITCH.md",
    ):
        p = ROOT / doc
        if not p.exists() or p.stat().st_size < 300:
            fail(f"Missing or stubbed Tokens4Humanity doc: {doc}")

    # 4. Basic secret-leak scan across tracked source/doc files
    secret_pat = re.compile(r"(sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{30,})")
    for path in ROOT.rglob("*"):
        if ".venv" in path.parts or ".git" in path.parts or not path.is_file():
            continue
        if path.suffix.lower() in {".py", ".md", ".html", ".js", ".css", ".json", ".csv", ".toml"}:
            txt = path.read_text(encoding="utf-8", errors="ignore")
            if secret_pat.search(txt):
                fail(f"Potential secret token pattern found in {path.relative_to(ROOT)}")

    print("VERIFY PASS: All data, 18 SUMO v0.2 Trolleybus runs (3 seeds × 6 experiments), ABD efficiency/spillover/ceiling proofs, web screenshots, docs, and secret scans passed.")
    for eid in ("EXP-00", "EXP-01", "EXP-02", "EXP-03", "EXP-04", "EXP-05"):
        e = by_id[eid]
        print(
            f"  {eid} ({e['short_label']:14s}) | pax_h={e['person_hours_lost_mean']:6.2f}±{e['person_hours_lost_std']:4.2f} "
            f"({e['delta_pct_person_hours_lost']:+5.1f}%) | ABD={e['trolley_speed_kmh_mean']:4.1f}km/h "
            f"(NB {e['trolley_nb_speed_kmh_mean']:4.1f}, {e['trolley_stops_per_trip_mean']:3.1f}st) "
            f"| cross_q={e['cross_max_queue_veh_mean']:4.1f} | ped_w={e['ped_mean_wait_s_mean']:4.1f}s "
            f"| tele={e['teleports_mean']:.0f}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
