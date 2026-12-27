# Experiment Registry (`v0.4` — Full Ablation, Strict Per-Run Safety & Paired CIs)

All experiments run headless **Eclipse SUMO `1.29.0.1`** via Python **TraCI** with **`--collision.check-junctions true`** on `net/pereira_barreto.net.xml` (`2,625` edges, `9` active corridor signals `S01..S09` + uncontrolled 2-link end node `S10`, `25` continuous pure Corredor ABD NB busway edges, `4` GPS-snapped real `Parada Metropolitana` stations, `21` cross-street routes across `7` junctions, `6` direct corridor turn routes across `5` junctions, and `24` pedestrian crossing routes across **all `8` pedestrian-signalized junctions** including `S04`).

Every run executes a **15-minute warm-up `[0, 900s)`**, a **1-hour measured morning rush `[900, 4500s)`**, and a **clean drain horizon up to `7200s`** (exiting early as soon as the network empties) across **10 deterministic seeds (`42..51` = 90 simulations total)** using Common Random Numbers (CRN) so bus dwells and pedestrian departures stay identical per seed across staggered and unstaggered runs. Delays include full `departDelay`. Per-seed rows live in [`results/runs.csv`](../results/runs.csv); 10-seed means, 95% Student-t CIs, and paired per-seed contrasts live in [`results/summary.json`](../results/summary.json).

---

## Summary Ledger (`Demonstrated (Uncalibrated Simulation)` · 90 Runs · 0 Unfinished · 70/70 Normal Runs Literal 0 Tele / 0 Coll)

Measured trips fixed identically across `EXP-00..06`: `2,273` (`1,940` cars incl. `1/6 ≈ 16.7%` of corridor cars taking direct side-street exits, `86` Corredor ABD trunk buses on routes `285/286/287/287PIR/287UBUS`, `7` mixed avenue route-196 buses, `240` pedestrians = `30/h` at each of 8 pedestrian-signalized intersections). `EXP-07` & `EXP-08` scale cars `1.25×` (`2,758` trips) as a **paired matched-demand control/intervention**.

| ID | Role | Trips | Unweighted Veh-Hr (`mean ± 95% CI`) | Paired Δ Veh-Hr (`vs ref`) | Person-Hr `Low / Mid / High` (`40-25 / 70-40 / 110-60`) | ABD Speed `NB Pure / SB Mixed*` (`km/h`) | Car Trip `NB / SB` (`s`) | Cross Max Q (`veh`) | Ped Wait (`s`, 8 sigs) | TSP (`OK / Blk`) | Telep / Coll (`mean`) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **EXP-00** | Hypothetical Control (`offset=0s`) | 2,273 | `109.3 ± 5.7` | `0.0` | `368 / 501 / 678` | `20.5 / 14.1` | `522 / 387` | `27.9` | `58.6` | `0 / 0` | **`0.0 / 0.0`** |
| **EXP-01** | Realistic Spillover Control (`+15s` main / `−15s` cross, ABD concurrent) | 2,273 | `97.9 ± 6.3` | `-11.4 ± 3.7` (`-10.4%`) | `324 / 440 / 596` (`-12.1%` mid) | `20.8 / 15.7` | `487 / 357` | **`30.9` (`+10.8%`)** | **`62.1` (`+6.0%`)** | `0 / 0` | **`0.0 / 0.0`** |
| **EXP-02** | One-Way NB Green Wave (`40 km/h`, verified `+travel_t % 120`) | 2,273 | `73.3 ± 5.5` | **`-36.0 ± 3.5` (`-32.9%`)** | `281 / 392 / 540` (`-21.8%` mid) | `20.2 / 17.4` | `389 / 311` | `23.7` (`-15.1%`) | `55.4` (`-5.4%`) | `0 / 0` | **`0.0 / 0.0`** |
| **EXP-03** | Bidirectional Balanced Wave (`38 km/h`, MAXBAND-style) | 2,273 | `87.8 ± 4.1` | `-21.5 ± 4.1` (`-19.6%`) | `322 / 446 / 611` (`-11.0%` mid) | `20.1 / 15.7` | `486 / 289` | `23.6` (`-15.4%`) | `55.1` (`-6.0%`) | `0 / 0` | **`0.0 / 0.0`** |
| **EXP-04** | NB Wave + CONTRAN-Safe Queue-Guarded `ABD-TSP` | 2,273 | `67.6 ± 5.4` | `-41.7 ± 3.7` (`-38.2%`) | `277 / 392 / 545` (`-21.8%` mid) | `20.0 / 17.1` | `357 / 308` | `24.6` (`-11.8%`) | `56.4` (`-3.8%`) | `133.9 / 3.9` | **`0.0 / 0.0`** |
| **EXP-05** | **Peak-Out Stagger Alone** (`15%` corridor cars ≈ `23%` core-peak; unsynced) | 2,273 | `82.7 ± 0.8` | `-26.6 ± 5.2` (`-24.3%`) | `285 / 394 / 539` (`-21.4%` mid) | `20.5 / 17.1` | `409 / 357` | `27.8` (`-0.4%`) | `58.2` (`-0.7%`) | `0 / 0` | **`0.0 / 0.0`** |
| **EXP-06** | **Combined Peak-Out Stagger + NB Wave + `ABD-TSP`** | 2,273 | **`48.6 ± 0.8`** | **`-60.7 ± 5.5` (`-55.5%`)** | **`216 / 313 / 442` (`-37.5%` mid)** | `20.1 / 20.2` | **`286 / 276`** | `24.9` (`-10.8%`) | `56.9` (`-3.0%`) | `131.2 / 2.0` | **`0.0 / 0.0`** |
| **EXP-07** | Saturation Stress Control (`1.25×` Car Demand, Unsynced) | 2,758 | `241.9 ± 8.1` | `0.0` (`EXP-07`) | `632 / 809 / 1045` | `20.5 / 10.5` | `846 / 521` | `39.1` | `56.5` | `0 / 0` | `0.1 / 0.1` |
| **EXP-08** | Saturation Stress Intervention (`1.25×` Car Demand, NB Wave + TSP) | 2,758 | `188.9 ± 6.6` | **`-53.0 ± 5.5` (`-21.9%` vs `EXP-07`)** | `510 / 661 / 862` (`-18.4%`) | `20.1 / 12.7` | `680 / 439` | `37.0` (`-5.4%`) | `56.4` (`-0.1%`) | `136.0 / 4.4` | `0.1 / 0.0` |

*\*OSM maps the central Corredor ABD median one-way NB north of `S08`; SB trunk buses run in mixed car lanes, so SB bus speed reflects mixed car-lane congestion rather than a segregated busway.*

---

## Paired Per-Seed Contrasts (`10` Seeds `42..51` · Common Random Numbers)

| Paired Contrast | Unweighted Veh-Hr (`Δ ± 95% CI`) | Person-Hr Mid (`Δ ± 95% CI`) | ABD NB Speed (`km/h`) | Cross Max Q (`veh`) | Ped Wait (`s`) |
|---|---:|---:|---:|---:|---:|
| **EXP-02 vs EXP-00** (NB Wave Alone vs Ref) | `-36.0 ± 3.5` (`-32.9%`, sig) | `-109.1 ± 20.7` (`-21.8%`, sig) | `-0.29 ± 0.16` (sig) | `-4.2 ± 2.5` (`-15.1%`, sig) | `-3.2 ± 2.3` (sig) |
| **EXP-05 vs EXP-00** (Stagger Alone vs Ref) | `-26.6 ± 5.2` (`-24.3%`, sig) | `-107.2 ± 17.6` (`-21.4%`, sig) | `+0.02 ± 0.17` (null) | `-0.1 ± 0.2` (null) | `-0.4 ± 1.2` (null) |
| **EXP-02 vs EXP-05** (NB Wave Alone vs Stagger Alone) | **`-9.4 ± 5.1` (`-11.4%`, sig)** | `-1.9 ± 24.1` (`-0.5%`, null) | `-0.31 ± 0.13` (sig) | **`-4.1 ± 2.6` (`-14.7%`, sig)** | `-2.8 ± 2.9` (null) |
| **EXP-04 vs EXP-02** (Incremental TSP on top of Wave) | `-5.7 ± 2.0` (`-7.8%`, sig) | **`-0.1 ± 16.7` (`0.0%`, null)** | **`-0.13 ± 0.04` (no gain)** | `+0.9 ± 0.5` (`+3.8%`, sig) | `+0.9 ± 0.7` (sig) |
| **EXP-06 vs EXP-04** (Incremental Stagger on top of Wave+TSP) | **`-18.9 ± 5.1` (`-28.0%`, sig)** | **`-78.9 ± 26.5` (`-20.1%`, sig)** | `+0.01 ± 0.02` (null) | `+0.3 ± 0.5` (null) | `+0.5 ± 1.0` (null) |
| **EXP-08 vs EXP-07** (`1.25×` Stress Wave+TSP vs Unsynced) | `-53.0 ± 5.5` (`-21.9%`, sig) | `-148.5 ± 28.7` (`-18.4%`, sig) | `-0.41 ± 0.23` (sig) | `-2.1 ± 3.5` (null) | `-0.0 ± 2.2` (null) |

---

## Audit History (Bugs Caught by Independent Adversarial Reviews & Fixed)

### Round 2 (`v0.3 → v0.4`, Claude Opus 5.5 re-review items `N1–N7`)
1. **Stagger attribution fixed (`N1`):** Added isolated `EXP-05` (Stagger Alone) separated from `EXP-06` (Stagger + Wave + TSP). Coordination alone (`EXP-02`: `−32.9%`) outperforms staggering alone (`EXP-05`: `−24.3%`) on vehicle-hours and cross-street queues, and combining both is complementary (`−55.5%`). Corrected stagger scope wording (`15%` of all corridor cars = `177` vehicles ≈ `23%` of core-peak corridor departures; cross-street cars untouched; institutional achievability not modeled).
2. **Literal `0` teleports & `0` collisions restored across `70/70` normal runs (`N2`):** Replaced the `v0.3` relaxed thresholds (`<= 0.15` / `<= 0.30`) by fixing the two underlying bugs: (a) removed the jug-handle turn loop (`turn_nb_001`) that dumped NB turning cars into the 13.2 m `154416243` pocket at `S06`, replacing it with `6` direct off-avenue exits across `5` active junctions (`S01, S03, S05, S06, S08`), and (b) implemented geometry-aware physical all-red clearance (`max(3s, ceil(via_len / 11 m/s) - 3s)`) from exact SUMO internal via-lane lengths so giant joined clusters (`S05`, `79–101 m`) clear before conflicting greens start. Restored strict per-run `teleports == 0` and `collisions == 0` assertions in `tests/test_simulation.py` and `scripts/verify_experiments.py` for all `70/70` runs of `EXP-00..06` (under `1.25×` oversaturation, `EXP-07 s=50` had `1` collision/`1` teleport and `EXP-08 s=42` had `1` teleport; `90/90` runs finished with `0` unfinished trips).
3. **Stale docs synchronized (`N3`):** Rewrote `docs/DISCUSSION_2_PITCH.md`, `RESEARCH_CHARTER.md`, and `AGENTS.md` to v0.4.
4. **TSP controller refined & null transit finding stated plainly (`N4`):** Updated `extend` to act on Stage 0's final vehicle-green phase (extending `ped_clear` where present instead of wasting extensions prematurely during `walk`) and restricted `early` return to the final cross stage before Stage 0. Removed the untested causal claim attributing TSP's flat bus speed to CONTRAN floors; now reports plainly that TSP gives zero Corredor ABD speed gain and zero net person-hour gain in this model.
5. **SB Corredor ABD mapping caveat surfaced everywhere (`N5`):** Removed SB ABD percentage headlines from summary cards and flagged `SB Mixed` as an OSM one-way-median mapping gap.
6. **Full 8/8 pedestrian-signalized intersection coverage & accurate docstrings (`N6`):** Multi-hop sidewalk discovery now routes `30` pedestrians/h at **all 8** pedestrian-signalized junctions (`S01, S03, S04, S05, S06, S07, S08, S09` — including `S04`), removed unused `TURN_FRACTION`, and corrected every docstring in `src/demand.py`.
7. **Common Random Numbers & true paired CIs (`N7`):** Isolated `random.Random(seed + 10_000)` inside `_apply_peak_out_stagger` (unit-tested for bit-exact bus dwells & pedestrian departures across runs) and computed true paired per-seed deltas and 95% Student-t CIs in `results/summary.json`.

### Round 1 (`v0.2 → v0.3`, Claude Opus 5.5 audit items `C1–C7, S1–S8`)
Fixed reversed SUMO offset sign (`+travel_t % C`, verified live in TraCI), replaced hand-crafted phases with DSATUR zero-foe 100%-coverage stages + CONTRAN Vol. V pedestrian walk/FDW clearance + `62 m` bus-bay setbacks, enabled `--collision.check-junctions true`, filtered off-avenue GTFS routes (`366/151/027EX1`), snapped stops to real `Parada Metropolitana` stations, added 15-min warm-up + `departDelay` + unweighted veh-h + 3-tier occupancy sensitivity + 10 seeds + paired `1.25×` controls, and removed all outcome-fitted test assertions and unsourced claims.
