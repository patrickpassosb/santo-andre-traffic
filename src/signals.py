"""
Signal timing plan generator for Av. Pereira Barreto & Corredor ABD (Santo André, SP).

v0.2 Corredor ABD Trolleybus Edition:
  - Explicitly controls dedicated median Corredor ABD signal links (`abd_nb_links | abd_sb_links`)
    alongside parallel Av. Pereira Barreto through carriageways (`nb_thru_links | sb_thru_links`).
  - Preserves 100% collision-free transitions (3s yellow + 1s all-red) and exact 90.0s cycles.
  - Supports `car_only_steal` negative control (`EXP-01`): steals +15s for car lanes from cross-streets
    AND cuts dedicated median Corredor ABD trolleybus green by -12s (modeling the exact failure mode
    Mayor Gilvan warned about: optimizing solo cars at the expense of trolleybuses & side streets).
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

CYCLE_S = 90.0
YELLOW_S = 3.0
ALLRED_S = 1.0
MIN_GREEN_S = 10.0


def _is_green_phase(state: str) -> bool:
    return ("G" in state or "g" in state) and ("y" not in state and "Y" not in state)


def _green_indices(state: str) -> set[int]:
    return {i for i, ch in enumerate(state) if ch in ("G", "g")}


def _make_yellow(prev_state: str, next_state: str) -> str:
    """Build safe yellow transition before all-red: every active green link turns yellow."""
    return "".join("y" if ch in ("G", "g") else "r" for ch in prev_state)


def _select_minimal_stages(tls_entry: dict, deprioritize_abd: bool = False) -> list[dict]:
    """
    Build clean, collision-free arterial signal stages covering:
      - Av. Pereira Barreto through carriageways (`nb_thru | sb_thru`)
      - Corredor ABD median trolleybus links (`abd_nb_links | abd_sb_links`)
      - Cross-street & pedestrian links (`cross_veh_links | ped_links`)

    In normal / ABD-protected plans (`deprioritize_abd=False`), parallel Corredor ABD median
    trolleybus links run concurrently with parallel main-corridor through lanes (same N-S axis,
    all cross-streets and pedestrian crossings strictly 'r').
    In `deprioritize_abd=True` (EXP-01 Negative Control), dedicated ABD median links are split out
    of the main car stage into a short separate trolleybus window so car-only priority demonstrably
    degrades trolleybus efficiency.
    """
    main_idx = set(tls_entry["main_veh_links"])
    cross_idx = set(tls_entry["cross_veh_links"])
    ped_idx = set(tls_entry["ped_links"])
    nb_thru = set(tls_entry.get("nb_thru_links", []))
    sb_thru = set(tls_entry.get("sb_thru_links", []))
    abd_thru = set(tls_entry.get("abd_nb_links", [])) | set(tls_entry.get("abd_sb_links", []))
    dedicated_abd = abd_thru - (nb_thru | sb_thru)
    n_links = tls_entry["num_links"]

    seen = set()
    green_states: list[str] = []
    for ph in tls_entry["default_phases"]:
        st = ph["state"]
        if len(st) == n_links and _is_green_phase(st) and st not in seen:
            seen.add(st)
            green_states.append(st)

    if not green_states:
        return [{"kind": "main", "state": "G" * n_links}]

    def cover_links(target: set[int], avoid_kind_idx: set[int] | None = None, max_stages: int = 2) -> list[str]:
        uncovered = set(target)
        chosen: list[str] = []
        while uncovered and len(chosen) < max_stages:
            best_st = None
            best_score = (-1, -1)
            for st in green_states:
                if st in chosen:
                    continue
                g = _green_indices(st)
                cov = len(uncovered & g)
                if cov == 0:
                    continue
                bonus = len(g & ped_idx) if avoid_kind_idx else len(g & target)
                score = (cov, bonus)
                if score > best_score:
                    best_score = score
                    best_st = st
            if best_st is None:
                break
            chosen.append(best_st)
            uncovered -= _green_indices(best_st)
        return chosen

    main_stages = cover_links(main_idx, max_stages=2)
    if (len(main_stages) > 1 and nb_thru and sb_thru) or dedicated_abd:
        # Build strictly non-conflicting arterial straight stage (no conflicting turn-ins onto ABD lanes)
        combined = ["r"] * n_links
        for idx in (nb_thru | sb_thru):
            if idx < n_links:
                combined[idx] = "G"
        if not (nb_thru | sb_thru) and main_stages:
            combined = list(main_stages[0])

        if not deprioritize_abd:
            # Protect Corredor ABD: dedicated median trolleybus links get FULL green alongside parallel avenue
            for idx in dedicated_abd:
                if idx < n_links:
                    combined[idx] = "G"
        else:
            # Negative control (EXP-01): strip dedicated ABD median green from the main car-only stage
            for idx in dedicated_abd:
                if idx < n_links:
                    combined[idx] = "r"

        main_stages = ["".join(combined)]

    # If EXP-01 stripped dedicated ABD median links, give them only a starved short separate stage
    abd_starved_stages: list[str] = []
    if deprioritize_abd and dedicated_abd:
        st_abd = ["r"] * n_links
        for idx in dedicated_abd:
            if idx < n_links:
                st_abd[idx] = "G"
        abd_starved_stages = ["".join(st_abd)]

    covered_by_main = set().union(*(_green_indices(s) for s in main_stages)) if main_stages else set()
    rem_cross = (cross_idx | ped_idx) - covered_by_main
    cross_stages = cover_links(rem_cross, avoid_kind_idx=main_idx, max_stages=2) if rem_cross else []
    cross_stages = [s for s in cross_stages if s not in main_stages]

    stages = (
        [{"kind": "main", "state": s} for s in main_stages]
        + [{"kind": "abd_starved", "state": s} for s in abd_starved_stages]
        + [{"kind": "cross", "state": s} for s in cross_stages]
    )
    return stages


def build_clean_cycle_phases(
    tls_entry: dict,
    target_cycle_s: float = CYCLE_S,
    main_delta_s: float = 0.0,
    deprioritize_abd: bool = False,
) -> list[dict]:
    """
    Build an exact 90.0s arterial signal cycle with clean yellow (3s) + all-red (1s) transitions.
    Baseline split: ~56% of available green to main corridor + Corredor ABD, ~44% to cross-streets/pedestrians.
    EXP-01 (main_delta_s=+15s, deprioritize_abd=True): steals +15s for car lanes from cross-streets
    and starves dedicated Corredor ABD median trolleybus signals to a short 14s window.
    """
    stages = _select_minimal_stages(tls_entry, deprioritize_abd=deprioritize_abd)
    n_stages = len(stages)

    if n_stages == 1:
        return [{"duration": target_cycle_s, "state": stages[0]["state"], "kind": stages[0]["kind"]}]

    trans_per_stage = YELLOW_S + ALLRED_S
    avail_green = target_cycle_s - n_stages * trans_per_stage

    main_stages = [s for s in stages if s["kind"] == "main"]
    abd_starved = [s for s in stages if s["kind"] == "abd_starved"]
    cross_stages = [s for s in stages if s["kind"] == "cross"]

    # Reserve starved 16s window for deprioritized ABD median signals in EXP-01
    abd_reserved = 0.0
    if abd_starved:
        for s in abd_starved:
            s["duration"] = 16.0
            abd_reserved += 16.0

    rem_green = max(16.0, avail_green - abd_reserved)

    if main_stages and cross_stages:
        base_main_share = 0.56
        main_total = round(rem_green * base_main_share, 1) + main_delta_s
        min_main = len(main_stages) * MIN_GREEN_S
        min_cross = len(cross_stages) * 6.0
        main_total = max(min_main, min(rem_green - min_cross, main_total))
        cross_total = round(rem_green - main_total, 1)

        per_main = round(main_total / len(main_stages), 1)
        per_cross = round(cross_total / len(cross_stages), 1)
        for s in main_stages:
            s["duration"] = per_main
        for s in cross_stages:
            s["duration"] = per_cross
    elif main_stages:
        per_main = round(rem_green / len(main_stages), 1)
        for s in main_stages:
            s["duration"] = per_main
    else:
        per_s = round(rem_green / max(1, len(cross_stages)), 1)
        for s in cross_stages:
            s["duration"] = per_s

    all_red = "r" * tls_entry["num_links"]
    phases: list[dict] = []
    for i, st in enumerate(stages):
        nxt = stages[(i + 1) % n_stages]
        phases.append({"duration": st["duration"], "state": st["state"], "kind": st["kind"]})
        phases.append({"duration": YELLOW_S, "state": _make_yellow(st["state"], nxt["state"]), "kind": "yellow"})
        phases.append({"duration": ALLRED_S, "state": all_red, "kind": "allred"})

    total = round(sum(p["duration"] for p in phases), 1)
    diff = round(target_cycle_s - total, 1)
    if abs(diff) >= 0.1:
        phases[0]["duration"] = round(phases[0]["duration"] + diff, 1)

    return phases


def build_tls_additional_file(
    topo: dict,
    out_path: Path,
    program_id: str,
    main_delta_s: float = 0.0,
    deprioritize_abd: bool = False,
    green_wave_speed_kmh: float | None = None,
    wave_direction: str = "NB",
) -> dict[str, dict]:
    """
    Write a SUMO <additional> XML file defining clean 90.0s traffic light programs
    for all corridor signals and return phase + lane metadata for TraCI ABD-TSP control.
    """
    root = ET.Element("additional")
    tls_meta: dict[str, dict] = {}
    max_dist = max((t["cum_dist_m"] for t in topo["corridor_tls"]), default=0.0)

    for t in topo["corridor_tls"]:
        phases = build_clean_cycle_phases(
            t,
            target_cycle_s=CYCLE_S,
            main_delta_s=main_delta_s,
            deprioritize_abd=deprioritize_abd,
        )
        main_phase_indices = [i for i, p in enumerate(phases) if p["kind"] == "main"]
        cross_phase_indices = [i for i, p in enumerate(phases) if p["kind"] == "cross"]

        if green_wave_speed_kmh and green_wave_speed_kmh > 0:
            v_ms = green_wave_speed_kmh / 3.6
            prog_dist = (max_dist - t["cum_dist_m"]) if wave_direction == "NB" else t["cum_dist_m"]
            travel_t = prog_dist / v_ms
            offset_s = round((-travel_t) % CYCLE_S, 1)
        else:
            offset_s = 0.0

        tl_elem = ET.SubElement(
            root,
            "tlLogic",
            id=t["tls_id"],
            type="static",
            programID=program_id,
            offset=f"{offset_s:.1f}",
        )
        for p in phases:
            ET.SubElement(tl_elem, "phase", duration=f"{p['duration']:.1f}", state=p["state"])

        tls_meta[t["tls_id"]] = {
            "label": t["label"],
            "cum_dist_m": t["cum_dist_m"],
            "offset_s": offset_s,
            "cycle_s": round(sum(p["duration"] for p in phases), 1),
            "main_green_total_s": round(sum(p["duration"] for p in phases if p["kind"] == "main"), 1),
            "cross_green_total_s": round(sum(p["duration"] for p in phases if p["kind"] == "cross"), 1),
            "main_phase_indices": main_phase_indices,
            "cross_phase_indices": cross_phase_indices,
            "phases": phases,
            "main_incoming_lanes": t["main_incoming_lanes"],
            "main_outgoing_lanes": t["main_outgoing_lanes"],
            "abd_incoming_lanes": t.get("abd_incoming_lanes", []),
            "abd_outgoing_lanes": t.get("abd_outgoing_lanes", []),
            "abd_detect_lanes": t.get("abd_detect_lanes", []),
            "main_detect_lanes": t.get("main_detect_lanes", []),
            "downstream_guard_lanes": t.get("downstream_guard_lanes", t["main_outgoing_lanes"]),
        }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    ET.indent(root, space="  ")
    ET.ElementTree(root).write(out_path, encoding="utf-8", xml_declaration=True)
    return tls_meta
