# Experiment Registry (`v0.5` — Standard ITE Red Clearance, Pure Ped Routes & 20-Seed Paired CIs)

All experiments run headless **Eclipse SUMO `1.29.0.1`** via Python **TraCI** with **`--collision.check-junctions true`** on `net/pereira_barreto.net.xml` (`2,625` edges, `9` active corridor signals `S01..S09` + uncontrolled 2-link end node `S10`, `25` continuous pure Corredor ABD NB busway edges, `4` GPS-snapped real `Parada Metropolitana` stations, `21` cross-street routes across `7` junctions, `6` direct corridor turn routes across `5` junctions, and `15` **TraCI-verified pure-signalized** pedestrian crossing routes across all `8` pedestrian-signalized intersections `S01, S03..S09` — traversing `0` unsignalized crossings).

Every run executes a **15-minute warm-up `[0, 900s)`**, a **1-hour measured morning rush `[900, 4500s)`**, and a **clean drain horizon up to `7200s`** (exiting early as soon as the network empties) across **20 committed seeds (`42..61` = 180 simulations total)** using 100% pure Common Random Numbers (bus dwells, pedestrian departures, AND individual vehicle route/turn assignments stay bit-identical per seed across scenarios). Delays include full `departDelay`. Per-seed rows live in [`results/runs.csv`](../results/runs.csv); 20-seed means, 95% Student-t CIs, and paired contrasts live in [`results/summary.json`](../results/summary.json).

---

## Summary Ledger (`Demonstrated (Uncalibrated Simulation)` · 180 Committed Runs · 0 Unfinished · 140/140 Committed Normal Runs 0 Tele / 0 Coll)

Measured trips fixed identically across `EXP-00..06`: `2,273` (`1,940` cars incl. `1/6 ≈ 16.7%` of corridor cars taking direct side-street exits, `86` Corredor ABD trunk buses on routes `285/286/287/287PIR/287UBUS`, `7` mixed avenue route-196 buses, `240` pedestrians = `30/h` on pure-signalized crossings at each of all 8 pedestrian-signalized intersections). `EXP-07` & `EXP-08` scale cars `1.25×` (`2,758` trips) as a **paired matched-demand control/intervention**.

*(Note on baseline shift across versions: `EXP-00` moved from `92.7` veh-h in `v0.3` to `109.3` in `v0.4` and `131.5` in `v0.5` because `v0.5` moved to a `150s` cycle accommodating standard ITE `(W + 4.5) / 11.0` red clearance without subtracting yellow, uniform `10.0s` minimum vehicle green on all stages, `S08` leading internal-pocket clearance, and 100% pure-signalized pedestrian routing across all 8 pedestrian signals.)*

| ID | Role | Trips | Unweighted Veh-Hr (`mean ± 95% CI`) | Paired Δ Veh-Hr (`vs ref`) | Person-Hr `Low / Mid / High` (`40-25 / 70-40 / 110-60`) | ABD Speed `NB Pure / SB Mixed*` (`km/h`) | Car Trip `NB / SB` (`s`) | Cross Max Q (`veh`) | Ped Wait (`s`, 8 pure sigs) | TSP (`OK / Blk`) | Telep / Coll (`mean`) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **EXP-00** | Hypothetical Control (`150s`, `offset=0s`) | 2,273 | `131.5 ± 4.2` | `0.0` | `418 / 564 / 758` | `19.5 / 13.8` | `596 / 393` | `37.0` | `64.6` | `0 / 0` | **`0.00 / 0.00`** |
| **EXP-01** | Realistic Spillover Control (`+15s` main / `−15s` cross, ABD concurrent) | 2,273 | `95.1 ± 3.4` | `-36.4 ± 2.3` (`-27.7%`) | `311 / 424 / 575` (`-24.7%` mid) | `20.8 / 16.0` | `441 / 345` | **`39.6` (`+7.0%`)** | **`69.5` (`+7.5%`)** | `0 / 0` | **`0.00 / 0.00`** |
| **EXP-02** | One-Way NB Green Wave (`40 km/h`, verified `+travel_t % 150`) | 2,273 | `99.2 ± 3.6` | `-32.3 ± 1.7` (`-24.6%`) | **`307 / 413 / 554` (`-26.7%` mid)** | **`20.9 / 17.0`** | `484 / 327` | **`34.5` (`-6.6%`)** | `65.3` (`+1.1%`, null) | `0 / 0` | **`0.00 / 0.00`** |
| **EXP-03** | Bidirectional Balanced Wave (`38 km/h`, MAXBAND-style) | 2,273 | `121.1 ± 2.8` | `-10.4 ± 3.0` (`-7.9%`) | `351 / 469 / 626` (`-16.7%` mid) | `18.4 / 19.9` | `647 / 282` | `36.2` (`-2.0%`) | `65.2` (`+0.9%`) | `0 / 0` | **`0.00 / 0.00`** |
| **EXP-04** | NB Wave + CONTRAN-Safe Queue-Guarded `ABD-TSP` | 2,273 | `91.7 ± 4.1` | `-39.7 ± 2.2` (`-30.2%`) | `289 / 391 / 527` (`-30.7%` mid) | `20.8 / 17.7` | `458 / 310` | `35.0` (`-5.5%`) | `67.8` (`+4.9%`) | `118.9 / 0.0` | **`0.00 / 0.00`** |
| **EXP-05** | **Partial Stagger Alone** (`15%` core-peak corridor ≈ `9.9%` corridor; unsynced) | 2,273 | `102.8 ± 1.5` | `-28.7 ± 3.6` (`-21.8%`) | `361 / 500 / 686` (`-11.3%` mid) | `19.5 / 14.4` | `457 / 371` | `37.1` (`+0.3%`) | `64.2` (`-0.7%`) | `0 / 0` | **`0.00 / 0.00`** |
| **EXP-06** | **Combined Partial Stagger + NB Wave + `ABD-TSP`** | 2,273 | **`63.7 ± 2.4`** | **`-67.8 ± 3.2` (`-51.6%`)** | **`242 / 341 / 474` (`-39.5%` mid)** | **`20.9 / 18.1`** | **`314 / 296`** | `34.9` (`-5.7%`) | `68.0` (`+5.1%`) | `113.8 / 0.1` | **`0.00 / 0.00`** |
| **EXP-07** | Saturation Stress Control (`1.25×` Car Demand, Unsynced) | 2,758 | `262.6 ± 4.3` | `0.0` (`EXP-07`) | `655 / 833 / 1070` | `19.5 / 11.2` | `907 / 496` | `48.5` | `66.1` | `0 / 0` | `0.15 / 0.15` |
| **EXP-08** | Saturation Stress Intervention (`1.25×` Car Demand, NB Wave + TSP) | 2,758 | `211.1 ± 4.7` | **`-51.5 ± 2.6` (`-19.6%` vs `EXP-07`)** | `508 / 642 / 820` (`-22.9%`) | `21.0 / 13.5` | `766 / 401` | `46.2` (`-4.5%`) | `68.5` (`+3.7%`) | `123.1 / 0.1` | `0.15 / 0.05` |

*\*OSM maps the central Corredor ABD median one-way NB north of `S08`; SB trunk buses run in mixed car lanes, so SB bus speed reflects mixed car-lane congestion rather than a segregated busway. Out-of-sample safety audit: beyond `140/140` clean committed normal runs (`seeds 42..61`), an independent 70-run unseen holdout (`seeds 62..71`, `EXP-00..06`) finished `69/70` clean with **`0/210` junction collisions, `0/210` car-pedestrian collisions, and `0/210` deadlock teleports across all 30 seeds** (`1` low-speed `5 cm` mid-block Krauss car-following nudge in `EXP-02 s67` on `937383964#4_1`).*

---

## Paired Per-Seed Contrasts (`20` Seeds `42..61` · Pure Common Random Numbers)

| Paired Contrast | Unweighted Veh-Hr (`Δ ± 95% CI`) | Person-Hr Mid (`Δ ± 95% CI`) | ABD NB Speed (`km/h`) | Cross Max Q (`veh`) | Ped Wait (`s`) |
|---|---:|---:|---:|---:|---:|
| **EXP-02 vs EXP-00** (NB Wave Alone vs Ref) | `-32.3 ± 1.7` (`-24.6%`, sig) | `-150.7 ± 10.2` (`-26.7%`, sig) | **`+1.45 ± 0.12` (`+7.4%`, sig)** | `-2.5 ± 1.4` (`-6.6%`, sig) | `+0.7 ± 1.8` (null) |
| **EXP-05 vs EXP-00** (Partial Stagger Alone vs Ref) | `-28.7 ± 3.6` (`-21.8%`, sig) | `-63.5 ± 10.7` (`-11.3%`, sig) | `+0.01 ± 0.03` (null) | `+0.1 ± 0.1` (null) | `-0.5 ± 0.4` (sig) |
| **EXP-02 vs EXP-05** (NB Wave Alone vs Partial Stagger Alone) | **`-3.6 ± 3.2` (`-3.5%`, sig)** | **`-87.3 ± 11.0` (`-17.4%`, sig)** | **`+1.45 ± 0.12` (`+7.4%`, sig)** | **`-2.6 ± 1.4` (`-6.9%`, sig)** | `+1.2 ± 1.7` (null) |
| **EXP-04 vs EXP-02** (Incremental TSP on top of Wave) | `-7.4 ± 2.0` (`-7.5%`, sig) | `-22.3 ± 9.2` (`-5.4%`, sig) | **`-0.09 ± 0.13` (null)** | `+0.4 ± 0.4` (null) | `+2.5 ± 0.5` (`+3.8%`, sig) |
| **EXP-06 vs EXP-04** (Incremental Stagger on top of Wave+TSP) | **`-28.1 ± 3.2` (`-30.6%`, sig)** | **`-49.5 ± 8.1` (`-12.7%`, sig)** | `+0.01 ± 0.10` (null) | `-0.1 ± 0.4` (null) | `+0.2 ± 0.8` (null) |
| **EXP-08 vs EXP-07** (`1.25×` Stress Wave+TSP vs Unsynced) | `-51.5 ± 2.6` (`-19.6%`, sig) | `-191.0 ± 15.9` (`-22.9%`, sig) | **`+1.54 ± 0.09` (`+7.9%`, sig)** | `-2.2 ± 3.1` (null) | `+2.4 ± 1.2` (`+3.7%`, sig) |

---

## Audit History (Three Rounds of Independent Read-Only Claude Opus 5.5 Reviews)

### Round 3 (`v0.4 → v0.5`, resolving Opus 5.5's `S1`, `M1–M3`, and `Minor 1–7`)
1. **Standard ITE red clearance + `S08` internal-pocket clearance (`S1`, `Minor 1`):** Replaced the `v0.4` yellow-subtracting all-red heuristic and unsourced `7.0s` overlap green with **standard ITE `(W + 4.5) / 11.0` red clearance** (without subtracting yellow: `5s` at `S01`/`S03`, `6–10s` at `S05`, `6s` at `S09`), uniform `10.0s` minimum vehicle green across all stages in a `150.0s` peak cycle, Stage-0 seeding of compatible arterial right-turn exits (`S08` link `22`), and a `3s` leading `internal_flush` clearance on joined clusters (`S08`). Result: **`140/140` committed normal runs (`seeds 42..61`) finished with `0` teleports & `0` collisions**, and an unseen 70-run holdout (`seeds 62..71`) achieved **`0/210` junction or pedestrian collisions across all 30 seeds** (`1` low-speed `5 cm` mid-block car-following nudge in `EXP-02 s67`).
2. **Realistic partial peak-out stagger + 100% route-preserving CRN (`M1`, `Minor 7`):** Changed staggering to shift **`15%` of core-peak corridor departures** (`117` cars ≈ `9.9%` of corridor cars on seed 42; 15-min NB bins `[112, 203, 214, 111] → [144, 172, 182, 142]`, preserving a realistic residual peak instead of flattening the hour completely) and assigned individual vehicle `(vid, route_id)` turn routes *before* staggering so turn assignments stay bit-identical per vehicle under CRN (unit-tested).
3. **100% TraCI-verified pure-signalized pedestrian routes (`M2`):** `scripts/build_network.py` now runs a live SUMO TraCI traversal filter keeping ONLY pedestrian routes that traverse `>= 1` signalized crossing of their claimed TLS and `0` unsignalized or foreign crossings (`15` verified routes across all `8` pedestrian-signalized intersections `S01, S03..S09`), guarded by a live TraCI unit test in `tests/test_simulation.py`.
4. **20-seed committed suite (`M3`, `Minor 3`):** Upgraded default committed runs from `10` to **`20` seeds (`42..61` = 180 runs)**, resolving the borderline TSP person-hour CI definitively (`EXP-04 vs EXP-02`: `0` speed gain for segregated NB ABD `[−0.09 ± 0.13 km/h, null]`; `−7.4 ± 2.0 h` veh-h and `−22.3 ± 9.2 h` mid pax-h driven by cars & mixed-lane SB buses, with `+2.5 ± 0.5s` pedestrian wait). Tightened `tests/test_simulation.py` to enforce standard ITE all-red durations, mandatory `ped_clear`, live TraCI pure-signalized ped traversal, and full route-preserving CRN.

### Round 2 (`v0.3 → v0.4`, Opus 5.5 items `N1–N7`)
Separated `EXP-05` (Stagger Alone) from `EXP-06` (Combined), eliminated the `154416243` jug-handle turn loop (`6` direct off-avenue exits across `5` junctions), added isolated-RNG CRN and true paired 95% Student-t CIs, refined TSP phase targeting, removed SB ABD headline hype, and synchronized stale docs.

### Round 1 (`v0.2 → v0.3`, Opus 5.5 items `C1–C7, S1–S8`)
Fixed reversed SUMO offset sign (`+travel_t % C`, verified live in TraCI), built DSATUR zero-foe 100%-coverage stages + CONTRAN Vol. V pedestrian walk/FDW clearance + `62 m` bus-bay setbacks, enabled `--collision.check-junctions true`, filtered off-avenue GTFS routes (`366/151/027EX1`), snapped stops to real `Parada Metropolitana` stations, added 15-min warm-up + `departDelay` + unweighted veh-h + 3-tier occupancy sensitivity + paired `1.25×` controls, and removed outcome-fitted test assertions.
