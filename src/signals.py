"""
Signal timing plan generator for Av. Pereira Barreto & Corredor ABD (Santo André, SP).

v0.5 Rigor & Safety Edition (fixes Opus 5.5 S1, Minor 1):
  - Zero-foe 100%-coverage DSATUR stage builder validated directly against SUMO's junction
    foe matrix (`foe_pairs` from <request foes> + shared target lanes). Zero G/G conflicts.
  - Every single movement and pedestrian crossing (including S08 Rua Caminho do Pilar through
    links and all crosswalks) receives green in at least one legal conflict-free stage.
  - CONTRAN Vol. V compliant pedestrian walk (>= 6s) + Flashing Don't Walk clearance
    (`ceil(crossing_length / 1.1 m/s)` seconds of pedestrian red before conflicting vehicles turn green).
  - Standard ITE red clearance interval (`allred_s = max(3s, ceil((W + L_veh) / v))`, without
    subtracting yellow, where W is netconvert's internal via-lane distance, L_veh = 4.5m, v = 11 m/s)
    paired with uniform 10.0s assumed minimum vehicle green across all stages inside a 150.0s peak cycle.
  - Exact SUMO offset sign verified in TraCI: positive `offset` delays Phase 0 to `t ≡ +offset (mod C)`.
"""
from __future__ import annotations

import math
import xml.etree.ElementTree as ET
from pathlib import Path

CYCLE_S = 150.0           # Standard peak-hour arterial cycle accommodating 6-stage S05 + full ITE all-red
YELLOW_S = 3.0
ALLRED_S = 3.0            # Minimum all-red floor
VEH_LENGTH_M = 4.5        # Standard passenger car length (matches demand.py vType="car")
VEH_CLEAR_SPEED_MS = 11.0 # Conservative clearing speed (~40 km/h) for ITE (W + L) / v red clearance
MIN_VEH_GREEN_S = 10.0    # Uniform assumed minimum vehicle green across all stages
PED_WALK_MIN_S = 6.0
PED_WALK_SPEED_MS = 1.1   # Conservative CONTRAN Vol. V clearance speed (1.1-1.2 m/s)


def _foe_map(tls_entry: dict) -> dict[int, set[int]]:
    n = tls_entry["num_links"]
    foes: dict[int, set[int]] = {k: set() for k in range(n)}
    for a, b in tls_entry.get("foe_pairs", []):
        if 0 <= a < n and 0 <= b < n:
            foes[a].add(b)
            foes[b].add(a)
    return foes


def _crossing_map(tls_entry: dict) -> dict[int, float]:
    return {int(k): float(v) for k, v in tls_entry.get("crossing_lengths_m", {}).items()}


def _via_len_map(tls_entry: dict) -> dict[int, float]:
    return {int(k): float(v) for k, v in tls_entry.get("via_lengths_m", {}).items()}


def _build_conflict_free_stages(tls_entry: dict) -> list[dict]:
    """
    Partition ALL links 0..n_links-1 into strictly foe-free stages via DSATUR graph coloring,
    seeding Stage 0 with primary arterial + Corredor ABD straight movements, then safely
    extending non-conflicting arterial/ABD links into compatible stages (NEMA-style overlap).
    """
    n_links = tls_entry["num_links"]
    if n_links == 0:
        return []
    foes = _foe_map(tls_entry)
    crossings = _crossing_map(tls_entry)

    if not tls_entry.get("is_active_signal", True):
        # Permanent-green uncontrolled end node (e.g. S10 with 2 links and 0 foes)
        return [
            {
                "kind": "main",
                "links": set(range(n_links)),
                "ped_links": set(),
                "ped_clear_s": 0.0,
                "min_green_s": CYCLE_S,
            }
        ]

    # Seed color 0 with primary arterial & Corredor ABD through movements, plus any compatible
    # arterial turn exits (`main_veh_links`) so right-turning avenue vehicles never block shared
    # through lanes behind a conflicting side-street crosswalk (e.g. S08 link 22 vs link 35).
    main_prio = list(
        dict.fromkeys(
            tls_entry.get("abd_nb_links", [])
            + tls_entry.get("nb_thru_links", [])
            + tls_entry.get("sb_thru_links", [])
        )
    )
    stage0_seed = list(dict.fromkeys(main_prio + tls_entry.get("main_veh_links", [])))
    color: dict[int, int] = {}
    for k in stage0_seed:
        if 0 <= k < n_links and all(color.get(nb) != 0 for nb in foes[k]):
            color[k] = 0

    # DSATUR coloring guarantees 100% of links (every vehicle turn & every ped crossing) are covered
    while len(color) < n_links:
        uncolored = [u for u in range(n_links) if u not in color]
        u = max(
            uncolored,
            key=lambda x: (len({color[nb] for nb in foes[x] if nb in color}), len(foes[x])),
        )
        used = {color[nb] for nb in foes[u] if nb in color}
        c = 0
        while c in used:
            c += 1
        color[u] = c

    n_cols = max(color.values()) + 1
    raw_sets: list[set[int]] = [{k for k, c in color.items() if c == col} for col in range(n_cols)]

    # Safe NEMA-style arterial overlap: greedily extend any main_prio link into compatible
    # stages, prioritizing whichever main_prio links currently have the FEWEST stages (so SB links
    # at S05 never get starved while NB/ABD hog overlaps!).
    # Never extend an upstream short-block internal feeder link inside a joined TLS unless at
    # least one of its downstream continuation links is ALSO green in that stage (prevents trapping
    # queued vehicles inside short internal blocks on top of crosswalks like S08 :6814331741_c0!).
    feeders = {int(k): set(v) for k, v in tls_entry.get("internal_feeders", {}).items()}
    main_prio_set = set(main_prio)
    stage_count = {k: sum(1 for st in raw_sets if k in st) for k in main_prio}
    for st in raw_sets[1:]:
        changed = True
        while changed:
            changed = False
            ordered_prio = sorted(main_prio, key=lambda k: stage_count[k])
            for k in ordered_prio:
                if k in st:
                    continue
                if any(k in foes[other] for other in st):
                    continue
                if k in feeders:
                    req_down = (feeders[k] & main_prio_set) or feeders[k]
                    if not req_down.issubset(st):
                        continue
                st.add(k)
                stage_count[k] += 1
                changed = True

    # Order stages so any stage containing main_prio is adjacent to Stage 0
    if len(raw_sets) > 2:
        stage0 = raw_sets[0]
        rest = raw_sets[1:]
        rest.sort(key=lambda s: -len(s & main_prio_set))
        raw_sets = [stage0] + rest

    # Mark primary arterial stages: Stage 0 PLUS any stage that is the SOLE/PRIMARY carrier of
    # a main_prio link not in Stage 0 (e.g., SB through links 4,5 at S05!).
    stage0_main = raw_sets[0] & main_prio_set
    missing_from_s0 = main_prio_set - stage0_main
    primary_main_indices = {0}
    for k in sorted(missing_from_s0):
        for idx in range(1, len(raw_sets)):
            if k in raw_sets[idx]:
                primary_main_indices.add(idx)
                break

    stages: list[dict] = []
    for idx, st in enumerate(raw_sets):
        peds_in_stage = {k for k in st if k in crossings}
        max_len = max((crossings[k] for k in peds_in_stage), default=0.0)
        ped_clear_s = float(math.ceil(max_len / PED_WALK_SPEED_MS)) if max_len > 0 else 0.0
        is_primary_main = idx in primary_main_indices
        is_overlap = (not is_primary_main) and bool(st & main_prio_set)
        min_green_s = max(MIN_VEH_GREEN_S, (PED_WALK_MIN_S + ped_clear_s) if ped_clear_s > 0 else MIN_VEH_GREEN_S)
        stages.append(
            {
                "kind": "main" if is_primary_main else ("main_overlap" if is_overlap else "cross"),
                "links": st,
                "ped_links": peds_in_stage,
                "ped_clear_s": ped_clear_s,
                "min_green_s": min_green_s,
            }
        )
    return stages


def build_clean_cycle_phases(
    tls_entry: dict,
    target_cycle_s: float = CYCLE_S,
    main_delta_s: float = 0.0,
) -> list[dict]:
    """
    Build an exact `target_cycle_s` (150.0s) conflict-free signal cycle with:
      - 100% link coverage (zero permanently-red movements or crossings)
      - Exact CONTRAN Vol. V pedestrian walk + Flashing Don't Walk clearance before conflicting greens
      - Standard ITE `(W + L_veh) / v` red clearance (without subtracting yellow) + 3s leading internal_flush on joined clusters
      - Realistic `main_delta_s` reallocation (respecting every stage's minimum green)
    """
    n_links = tls_entry["num_links"]
    stages = _build_conflict_free_stages(tls_entry)
    n_stages = len(stages)
    if n_stages == 0:
        return []

    if n_stages == 1:
        st_str = "".join("G" if i in stages[0]["links"] else "r" for i in range(n_links))
        return [
            {
                "duration": target_cycle_s,
                "state": st_str,
                "kind": "main",
                "min_duration_s": target_cycle_s,
                "ped_clear_s": 0.0,
            }
        ]

    via_lens = _via_len_map(tls_entry)
    feeders = {int(k): set(v) for k, v in tls_entry.get("internal_feeders", {}).items()}
    # Identify stages that drop upstream short-block feeders simultaneously with their downstream
    # exits inside a joined cluster (e.g., S08 links 17,18 -> 937371426 -> 23,24). Emitting a 3s
    # leading cut-off ("internal clearance") flushes the internal pocket empty before downstream
    # turns yellow so no vehicle stops on top of an internal crosswalk like S08 :6814331741_c0.
    stage_flush_links: list[set[int]] = []
    for i, st in enumerate(stages):
        nxt = stages[(i + 1) % n_stages]
        dropping_veh = (st["links"] - nxt["links"]) - st["ped_links"]
        # Only root upstream feeders (links that feed another dropping link, not downstream of one)
        drop_feeders = {k for k in dropping_veh if k in feeders and (feeders[k] & dropping_veh)}
        fed_targets = {d for k in drop_feeders for d in feeders[k]}
        root_feeders = drop_feeders - fed_targets
        stage_flush_links.append(root_feeders)

    # Standard ITE red clearance interval: r = max(3s, ceil((W + L_veh) / v)) without subtracting yellow
    stage_allreds: list[float] = []
    for i, st in enumerate(stages):
        nxt = stages[(i + 1) % n_stages]
        dropping_veh = (st["links"] - nxt["links"]) - st["ped_links"]
        max_drop_via = max((via_lens.get(k, 0.0) for k in dropping_veh), default=0.0)
        ite_ar = (
            max(ALLRED_S, float(math.ceil((max_drop_via + VEH_LENGTH_M) / VEH_CLEAR_SPEED_MS)))
            if max_drop_via > 0.0
            else ALLRED_S
        )
        stage_allreds.append(ite_ar)

    total_intergreen = sum(
        YELLOW_S + ar + (YELLOW_S if stage_flush_links[i] else 0.0)
        for i, ar in enumerate(stage_allreds)
    )
    avail_green = target_cycle_s - total_intergreen
    min_sum = sum(s["min_green_s"] for s in stages)
    if avail_green < min_sum:
        raise ValueError(
            f"Cycle {target_cycle_s}s too short for CONTRAN minimums + physical clearance at {tls_entry['tls_id']}: "
            f"avail={avail_green}s < min_sum={min_sum}s"
        )

    surplus = avail_green - min_sum
    # Allocate surplus green: default ~65% across primary arterial main stages (e.g. Stage 0 NB+ABD
    # AND Stage 1 SB at S05!), ~35% across remaining cross/turn stages.
    # Under realistic car-favoring control (`main_delta_s > 0`), shift surplus toward main stages
    # while STILL honoring every cross/ped stage's minimum green floor.
    main_stages = [s for s in stages if s["kind"] == "main"]
    other_stages = [s for s in stages if s["kind"] != "main"]
    base_main_surplus = round(surplus * 0.65, 1)
    main_surplus = max(0.0, min(surplus, base_main_surplus + main_delta_s))
    other_surplus = round(surplus - main_surplus, 1)

    per_main = round(main_surplus / len(main_stages), 1) if main_stages else 0.0
    for s in main_stages:
        s["duration"] = round(s["min_green_s"] + per_main, 1)
    per_other = round(other_surplus / len(other_stages), 1) if other_stages else 0.0
    for s in other_stages:
        s["duration"] = round(s["min_green_s"] + per_other, 1)

    # Fix any 0.1s rounding drift on Stage 0
    dur_diff = round(avail_green - sum(s["duration"] for s in stages), 1)
    if abs(dur_diff) >= 0.1:
        stages[0]["duration"] = round(stages[0]["duration"] + dur_diff, 1)

    # Emit SUMO phases: [Walk+Green, (optional FDW Ped Clearance), Yellow, AllRed] per stage
    phases: list[dict] = []
    for i, st in enumerate(stages):
        nxt = stages[(i + 1) % n_stages]
        cur_links = st["links"]
        nxt_links = nxt["links"]
        dropping_peds = st["ped_links"] - nxt_links
        dropping_all = cur_links - nxt_links
        staying_green = cur_links & nxt_links

        full_state = "".join("G" if k in cur_links else "r" for k in range(n_links))
        ped_clear_s = st["ped_clear_s"] if dropping_peds else 0.0
        walk_dur = round(st["duration"] - ped_clear_s, 1)

        # 1. Main green / pedestrian walk phase
        phases.append(
            {
                "duration": walk_dur,
                "state": full_state,
                "kind": st["kind"],
                "stage_idx": i,
                "min_duration_s": round(st["min_green_s"] - ped_clear_s, 1),
                "ped_clear_s": ped_clear_s,
            }
        )

        # 2. CONTRAN Flashing Don't Walk pedestrian clearance (dropping peds -> 'r', vehicles stay 'G')
        if ped_clear_s > 0.0:
            fdw_state = "".join(
                "r" if k in dropping_peds else ("G" if k in cur_links else "r")
                for k in range(n_links)
            )
            phases.append(
                {
                    "duration": ped_clear_s,
                    "state": fdw_state,
                    "kind": "ped_clear",
                    "stage_idx": i,
                    "min_duration_s": ped_clear_s,
                    "ped_clear_s": ped_clear_s,
                }
            )

        # 2b. Optional 3s leading internal-pocket clearance for joined clusters (e.g. S08):
        # cut off root upstream feeders ('y') while downstream exits stay 'G' to flush the pocket.
        flush_set = stage_flush_links[i]
        if flush_set:
            flush_state = "".join(
                "r"
                if k in dropping_peds
                else ("y" if k in flush_set else ("G" if k in cur_links else "r"))
                for k in range(n_links)
            )
            phases.append(
                {
                    "duration": YELLOW_S,
                    "state": flush_state,
                    "kind": "internal_flush",
                    "stage_idx": i,
                    "min_duration_s": YELLOW_S,
                    "ped_clear_s": 0.0,
                }
            )

        # 3. Vehicle yellow phase (flushed feeders -> 'r', other dropping non-ped links -> 'y', staying -> 'G')
        yel_state = "".join(
            "G"
            if k in staying_green
            else (
                "r"
                if k in flush_set
                else ("y" if (k in dropping_all and k not in st["ped_links"]) else "r")
            )
            for k in range(n_links)
        )
        phases.append(
            {
                "duration": YELLOW_S,
                "state": yel_state,
                "kind": "yellow",
                "stage_idx": i,
                "min_duration_s": YELLOW_S,
                "ped_clear_s": 0.0,
            }
        )

        # 4. All-red clearance (geometry-aware; only staying non-conflicting overlap links remain 'G')
        ar_s = stage_allreds[i]
        red_state = "".join("G" if k in staying_green else "r" for k in range(n_links))
        phases.append(
            {
                "duration": ar_s,
                "state": red_state,
                "kind": "allred",
                "stage_idx": i,
                "min_duration_s": ar_s,
                "ped_clear_s": 0.0,
            }
        )

    # Final exact cycle check
    total = round(sum(p["duration"] for p in phases), 1)
    diff = round(target_cycle_s - total, 1)
    if abs(diff) >= 0.1:
        phases[0]["duration"] = round(phases[0]["duration"] + diff, 1)
    return phases


def _compute_bidirectional_offsets(
    active_tls: list[dict],
    phases_by_tid: dict[str, list[dict]],
    speed_kmh: float = 38.0,
    cycle_s: float = CYCLE_S,
    nb_weight: float = 0.55,
) -> dict[str, float]:
    """
    Deterministic MAXBAND-style bidirectional green-wave offset optimizer for NB + SB progression.
    Uses EACH signal's TRUE green intervals for NB (`nb_thru_links`) and SB (`sb_thru_links`)
    so split-stage signals like S05 (where SB runs in Stage 1) are modeled accurately.
    Positive offset_s means Phase 0 starts at `t ≡ +offset_s (mod cycle_s)` in SUMO.
    """
    if not active_tls:
        return {}
    v_ms = speed_kmh / 3.6
    dists = [t["cum_dist_m"] for t in active_tls]
    max_d = max(dists)
    n = len(active_tls)

    def green_intervals_for(t: dict, link_key: str) -> list[tuple[float, float]]:
        links = t.get(link_key) or t.get("abd_nb_links") or []
        ph = phases_by_tid[t["tls_id"]]
        if not links:
            return [(0.0, cycle_s)]
        intervals: list[tuple[float, float]] = []
        cur_t = 0.0
        for p in ph:
            dur = p["duration"]
            st = p["state"]
            if any(k < len(st) and st[k] == "G" for k in links):
                if intervals and abs(intervals[-1][1] - cur_t) < 0.2:
                    intervals[-1] = (intervals[-1][0], cur_t + dur)
                else:
                    intervals.append((cur_t, cur_t + dur))
            cur_t += dur
        return intervals or [(0.0, cycle_s)]

    nb_wins = [green_intervals_for(t, "nb_thru_links") for t in active_tls]
    sb_wins = [green_intervals_for(t, "sb_thru_links") for t in active_tls]

    def in_any(arr: float, wins: list[tuple[float, float]]) -> bool:
        for lo, hi in wins:
            if lo <= arr < hi:
                return True
        return False

    def dir_score(offsets: list[float], direction: str) -> float:
        wins_list = nb_wins if direction == "NB" else sb_wins
        step = 2
        total_pts = int(cycle_s) // step
        full_hits = 0.0
        avg_hits = 0.0
        for u in range(0, int(cycle_s), step):
            hits = 0
            for idx in range(n):
                travel_d = (max_d - dists[idx]) if direction == "NB" else dists[idx]
                arr = (u + travel_d / v_ms - offsets[idx]) % cycle_s
                if in_any(arr, wins_list[idx]):
                    hits += 1
            if hits == n:
                full_hits += 1.0
            avg_hits += hits / n
        return (0.65 * (full_hits / total_pts)) + (0.35 * (avg_hits / total_pts))

    offsets = [round(((max_d - dists[i]) / v_ms) % cycle_s, 1) for i in range(n)]
    sb_weight = 1.0 - nb_weight

    def obj(offs: list[float]) -> float:
        return nb_weight * dir_score(offs, "NB") + sb_weight * dir_score(offs, "SB")

    best_val = obj(offsets)
    for _pass in range(3):
        improved = False
        for i in range(n):
            best_oi = offsets[i]
            for cand in range(0, int(cycle_s), 3):
                offsets[i] = float(cand)
                val = obj(offsets)
                if val > best_val + 1e-6:
                    best_val = val
                    best_oi = float(cand)
                    improved = True
            offsets[i] = best_oi
        if not improved:
            break

    return {active_tls[i]["tls_id"]: round(offsets[i] % cycle_s, 1) for i in range(n)}


def build_tls_additional_file(
    topo: dict,
    out_path: Path,
    program_id: str,
    main_delta_s: float = 0.0,
    green_wave_speed_kmh: float | None = None,
    wave_direction: str = "NB",
) -> dict[str, dict]:
    """
    Write a SUMO <additional> XML file defining clean 150.0s conflict-free, CONTRAN + ITE-cleared
    traffic light programs for all corridor signals and return phase + lane metadata for TraCI.

    CRITICAL OFFSET SIGN (C1 fix, verified in SUMO TraCI):
      In SUMO, `<tlLogic offset="X">` starts Phase 0 at `t ≡ +X (mod cycle_s)`.
      So for NB traffic entering at S09 (cum_dist=max_d) and traveling north to S01 (cum_dist=0),
      `prog_dist = max_d - cum_dist` and `offset_s = +(prog_dist / v_ms) % cycle_s`.
    """
    root = ET.Element("additional")
    tls_meta: dict[str, dict] = {}
    active_tls = [t for t in topo["corridor_tls"] if t.get("is_active_signal", True)]
    max_active_dist = max((t["cum_dist_m"] for t in active_tls), default=0.0)

    # First build all phases so we know each signal's exact Stage 0 arterial green duration
    phases_by_tid: dict[str, list[dict]] = {}
    stage0_green_by_tid: dict[str, float] = {}
    for t in topo["corridor_tls"]:
        ph = build_clean_cycle_phases(t, target_cycle_s=CYCLE_S, main_delta_s=main_delta_s)
        phases_by_tid[t["tls_id"]] = ph
        # Total Stage 0 vehicle green (walk + FDW ped clearance where vehicles remain 'G')
        s0_veh_g = sum(p["duration"] for p in ph if p.get("stage_idx", 0) == 0 and p["kind"] in ("main", "ped_clear"))
        stage0_green_by_tid[t["tls_id"]] = s0_veh_g

    bidir_offsets: dict[str, float] = {}
    if green_wave_speed_kmh and green_wave_speed_kmh > 0 and wave_direction == "BOTH":
        bidir_offsets = _compute_bidirectional_offsets(
            active_tls, phases_by_tid, speed_kmh=green_wave_speed_kmh, cycle_s=CYCLE_S
        )

    for t in topo["corridor_tls"]:
        tid = t["tls_id"]
        phases = phases_by_tid[tid]
        is_active = t.get("is_active_signal", True)
        main_phase_indices = [i for i, p in enumerate(phases) if p["kind"] == "main"]
        cross_phase_indices = [i for i, p in enumerate(phases) if p["kind"] == "cross"]

        if not is_active or not green_wave_speed_kmh or green_wave_speed_kmh <= 0:
            offset_s = 0.0
        elif wave_direction == "BOTH":
            offset_s = bidir_offsets.get(tid, 0.0)
        else:
            v_ms = green_wave_speed_kmh / 3.6
            prog_dist = (max_active_dist - t["cum_dist_m"]) if wave_direction == "NB" else t["cum_dist_m"]
            travel_t = prog_dist / v_ms
            # POSITIVE offset delays Phase 0 start to t ≡ +travel_t (mod CYCLE_S) in SUMO!
            offset_s = round(travel_t % CYCLE_S, 1)

        tl_elem = ET.SubElement(
            root,
            "tlLogic",
            id=tid,
            type="static",
            programID=program_id,
            offset=f"{offset_s:.1f}",
        )
        for p in phases:
            ET.SubElement(tl_elem, "phase", duration=f"{p['duration']:.1f}", state=p["state"])

        tls_meta[tid] = {
            "label": t["label"],
            "is_active_signal": is_active,
            "cum_dist_m": t["cum_dist_m"],
            "offset_s": offset_s,
            "cycle_s": round(sum(p["duration"] for p in phases), 1),
            "main_green_total_s": round(stage0_green_by_tid[tid], 1),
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
