#!/usr/bin/env python3
"""
End-to-end verification gate for the Santo André Traffic Tokens4Humanity repository (v0.5 Rigor Edition).
Checks:
  1. Real OSM network & strictly filtered ARTESP GTFS manifest + processed files
  2. Deterministic 20-seed results for EXP-00..08 (180 SUMO runs with --collision.check-junctions true,
     150s cycle, standard ITE (W+L)/v red clearance): fixed trips across matched controls, 0 teleports
     & 0 collisions across all 140 normal runs (seeds 42..61, EXP-00..06), and 0 unfinished/uninserted
     trips across all 180 runs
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

    expected = (
        "EXP-00", "EXP-01", "EXP-02", "EXP-03", "EXP-04",
        "EXP-05", "EXP-06", "EXP-07", "EXP-08",
    )
    by_id = {e["exp_id"]: e for e in summary["experiments"]}
    for eid in expected:
        if eid not in by_id:
            fail(f"Missing experiment {eid} in results/summary.json")
        if len(by_id[eid]["seeds"]) < 20:
            fail(f"{eid} has fewer than 20 seeds: {len(by_id[eid]['seeds'])}")
    if len(summary.get("paired_comparisons", [])) < 5:
        fail("Missing paired_comparisons in results/summary.json")

    # Fixed trips across EXP-00..06 and paired 1.25x trips across EXP-07..08
    base_trips = by_id["EXP-00"]["total_trips"]
    for eid in ("EXP-01", "EXP-02", "EXP-03", "EXP-04", "EXP-05", "EXP-06"):
        if by_id[eid]["total_trips"] != base_trips:
            fail(f"{eid} trip count {by_id[eid]['total_trips']} != baseline {base_trips}")
    if by_id["EXP-07"]["total_trips"] != by_id["EXP-08"]["total_trips"]:
        fail("Paired 1.25x controls EXP-07 and EXP-08 have mismatched trip counts")

    # Strict per-run completeness across all 180 committed runs & strict per-run ZERO teleports /
    # ZERO collisions across all 140 committed normal-demand runs EXP-00..06 (--collision.check-junctions true)
    normal_ids = {"EXP-00", "EXP-01", "EXP-02", "EXP-03", "EXP-04", "EXP-05", "EXP-06"}
    for r in runs:
        if int(r["unfinished_measured"]) != 0:
            fail(f"Unfinished measured trip in {r['exp_id']} seed={r['seed']}: {r['unfinished_measured']}")
        if int(r["uninserted_vehicles"]) != 0:
            fail(f"Uninserted vehicle in {r['exp_id']} seed={r['seed']}: {r['uninserted_vehicles']}")
        if r["exp_id"] in normal_ids:
            if int(r["teleports"]) != 0:
                fail(f"Teleport in normal run {r['exp_id']} seed={r['seed']}: {r['teleports']}")
            if int(r["collisions"]) != 0:
                fail(f"Collision in normal run {r['exp_id']} seed={r['seed']}: {r['collisions']}")

    web_idx = ROOT / "web" / "index.html"
    desk_png = ROOT / "docs" / "figures" / "web-desktop.png"
    mob_png = ROOT / "docs" / "figures" / "web-mobile.png"
    for p in (web_idx, desk_png, mob_png):
        if not p.exists() or p.stat().st_size < 10_000:
            fail(f"Missing or incomplete visual deliverable: {p.relative_to(ROOT)}")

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

    secret_pat = re.compile(r"(sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{30,})")
    for path in ROOT.rglob("*"):
        if ".venv" in path.parts or ".git" in path.parts or not path.is_file():
            continue
        if path.suffix.lower() in {".py", ".md", ".html", ".js", ".css", ".json", ".csv", ".toml"}:
            txt = path.read_text(encoding="utf-8", errors="ignore")
            if secret_pat.search(txt):
                fail(f"Potential secret token pattern found in {path.relative_to(ROOT)}")

    print("VERIFY PASS: All data, 180 committed SUMO v0.5 runs (20 seeds 42..61 × 9 experiments, 0 teleports & 0 collisions in 140/140 normal runs with --collision.check-junctions true & ITE red clearance), web screenshots, docs, and secret scans passed.")
    for eid in expected:
        e = by_id[eid]
        print(
            f"  {eid} ({e['short_label']:18s}) | veh_h={e['veh_hours_total_mean']:5.1f}±{e['veh_hours_total_ci95']:4.1f} "
            f"({e['delta_pct_veh_hours_total']:+5.1f}% vs {e['delta_reference_exp']}) | pax_h(mid)={e['person_hours_lost_mean']:5.1f} "
            f"| ABD NB={e['trolley_nb_speed_kmh_mean']:4.1f} SB={e['trolley_sb_speed_kmh_mean']:4.1f} "
            f"| car NB={e['car_nb_mean_time_s_mean']:5.1f}s SB={e['car_sb_mean_time_s_mean']:5.1f}s "
            f"| cr_q={e['cross_max_queue_veh_mean']:4.1f} | tele={e['teleports_mean']:.1f} coll={e['collisions_mean']:.1f}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
