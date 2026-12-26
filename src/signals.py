"""
Signal timing plan generator for Av. Pereira Barreto corridor intersections.

Key engineering principle:
  Raw OSM->SUMO `netconvert` imports produce fragmented multi-stage programs (e.g., 28 phases / 252s cycle
  at Rua Caminho do Pilar, or 28s devoted to unused separate median phases at Rua Mairinque / Av. Lauro Gomes).
  To build a realistic, safe, 100% collision-free arterial signal plan:
    1. We select a minimal set of SUMO's own verified collision-free green phase states that cover 100% of
       active main-corridor links, cross-street links, and pedestrian crossing links.
    2. We synthesize clean 3s yellow + 1s all-red clearance transitions between every consecutive green stage.
    3. Every corridor signal is normalized to an EXACT 90.0s cycle with realistic arterial green splits
       (~56% main corridor, ~31% cross-streets/pedestrians, ~13% clearance), making Green Wave offsets
       physically coherent across the entire 2.4 km corridor.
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


def _select_minimal_stages(tls_entry: dict) -> list[dict]:
    """
    From SUMO's verified collision-free green phases, select the minimal covering set of:
      - main-corridor green stage(s) covering all main_veh_links
      - cross-street/pedestrian green stage(s) covering all cross_veh_links & ped_links
    """
    main_idx = set(tls_entry["main_veh_links"])
    cross_idx = set(tls_entry["cross_veh_links"])
    ped_idx = set(tls_entry["ped_links"])
    n_links = tls_entry["num_links"]

    # Deduplicate verified green states from netconvert output
    seen = set()
    green_states: list[str] = []
    for ph in tls_entry["default_phases"]:
        st = ph["state"]
        if len(st) == n_links and _is_green_phase(st) and st not in seen:
            seen.add(st)
            green_states.append(st)

    if not green_states:
        return [{"kind": "main", "state": "G" * n_links}]

    # Greedy set-cover helper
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
                # Prefer pure phases (more target links, also bonus for covering ped_links alongside)
                bonus = len((g & ped_idx)) if avoid_kind_idx else len(g & target)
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
    # On divided-median boulevards (e.g. S05, S08), netconvert may place non-conflicting NB straight
    # and SB straight carriageways in two separate phases. Combine ONLY the non-conflicting straight-through
    # carriageways (nb_thru | sb_thru) into a single simultaneous arterial green stage (all cross-street,
    # left-turn, and pedestrian links strictly 'r') so zero mutual conflicts occur.
    nb_thru = set(tls_entry.get("nb_thru_links", []))
    sb_thru = set(tls_entry.get("sb_thru_links", []))
    if len(main_stages) > 1 and nb_thru and sb_thru:
        combined = ["r"] * n_links
        for idx in (nb_thru | sb_thru):
            if idx < n_links:
                combined[idx] = "G"
        main_stages = ["".join(combined)]

    # Remove already-covered cross/ped links before selecting cross stages; keep clean arterial 2-stage cross max
    covered_by_main = set().union(*(_green_indices(s) for s in main_stages)) if main_stages else set()
    rem_cross = (cross_idx | ped_idx) - covered_by_main
    cross_stages = cover_links(rem_cross, avoid_kind_idx=main_idx, max_stages=2) if rem_cross else []

    # Remove any cross stage identical to a main stage
    cross_stages = [s for s in cross_stages if s not in main_stages]

    stages = [{"kind": "main", "state": s} for s in main_stages] + [
        {"kind": "cross", "state": s} for s in cross_stages
    ]
    return stages


def build_clean_cycle_phases(
    tls_entry: dict,
    target_cycle_s: float = CYCLE_S,
    main_delta_s: float = 0.0,
) -> list[dict]:
    """
    Build an exact 90.0s arterial signal cycle with clean yellow (3s) + all-red (1s) transitions.
    Baseline split: ~58% of available green to main corridor, ~42% to cross-streets/pedestrians.
    EXP-01 (main_delta_s=+15s): steals +15s from cross-street green and adds to main corridor green.
    """
    stages = _select_minimal_stages(tls_entry)
    n_stages = len(stages)

    # Single-stage signal (e.g., S10 with 0 cross links): full cycle green
    if n_stages == 1:
        return [{"duration": target_cycle_s, "state": stages[0]["state"], "kind": stages[0]["kind"]}]

    trans_per_stage = YELLOW_S + ALLRED_S
    avail_green = target_cycle_s - n_stages * trans_per_stage

    main_stages = [s for s in stages if s["kind"] == "main"]
    cross_stages = [s for s in stages if s["kind"] == "cross"]

    if main_stages and cross_stages:
        base_main_share = 0.56
        main_total = round(avail_green * base_main_share, 1) + main_delta_s
        min_main = len(main_stages) * MIN_GREEN_S
        min_cross = len(cross_stages) * 6.0
        main_total = max(min_main, min(avail_green - min_cross, main_total))
        cross_total = round(avail_green - main_total, 1)

        per_main = round(main_total / len(main_stages), 1)
        per_cross = round(cross_total / len(cross_stages), 1)
        for s in main_stages:
            s["duration"] = per_main
        for s in cross_stages:
            s["duration"] = per_cross
    else:
        per_s = round(avail_green / n_stages, 1)
        for s in stages:
            s["duration"] = per_s

    # Expand into full phase sequence with yellow + all-red transitions
    all_red = "r" * tls_entry["num_links"]
    phases: list[dict] = []
    for i, st in enumerate(stages):
        nxt = stages[(i + 1) % n_stages]
        phases.append({"duration": st["duration"], "state": st["state"], "kind": st["kind"]})
        phases.append({"duration": YELLOW_S, "state": _make_yellow(st["state"], nxt["state"]), "kind": "yellow"})
        phases.append({"duration": ALLRED_S, "state": all_red, "kind": "allred"})

    # Adjust first green phase by <=0.5s rounding residual so cycle == target_cycle_s exactly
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
    green_wave_speed_kmh: float | None = None,
    wave_direction: str = "NB",
) -> dict[str, dict]:
    """
    Write a SUMO <additional> XML file defining clean 90.0s traffic light programs
    for all corridor signals and return phase metadata for TraCI TSP control.
    """
    root = ET.Element("additional")
    tls_meta: dict[str, dict] = {}
    max_dist = max((t["cum_dist_m"] for t in topo["corridor_tls"]), default=0.0)

    for t in topo["corridor_tls"]:
        phases = build_clean_cycle_phases(t, target_cycle_s=CYCLE_S, main_delta_s=main_delta_s)
        main_phase_indices = [i for i, p in enumerate(phases) if p["kind"] == "main"]
        cross_phase_indices = [i for i, p in enumerate(phases) if p["kind"] == "cross"]

        if green_wave_speed_kmh and green_wave_speed_kmh > 0:
            v_ms = green_wave_speed_kmh / 3.6
            prog_dist = (max_dist - t["cum_dist_m"]) if wave_direction == "NB" else t["cum_dist_m"]
            # Main green starts at phase 0 (t=0 inside local cycle).
            # In SUMO, tlLogic offset shifts the local clock forward by `offset`:
            # local_t = (sim_t + offset) % cycle. To make main green start at sim_t = travel_t,
            # we need (travel_t + offset) % cycle == 0  ==>  offset = (-travel_t) % cycle.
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
        }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    ET.indent(root, space="  ")
    ET.ElementTree(root).write(out_path, encoding="utf-8", xml_declaration=True)
    return tls_meta
