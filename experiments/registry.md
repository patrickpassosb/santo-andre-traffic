# Experiment Registry (`v0.3` — Post-Adversarial-Audit Rigor Edition)

All experiments run headless **Eclipse SUMO `1.29.0.1`** via Python **TraCI** with **`--collision.check-junctions true`** on `net/pereira_barreto.net.xml` (`2,625` edges, `9` active corridor signals `S01..S09` + uncontrolled 2-link end node `S10`, `25` continuous pure Corredor ABD NB busway edges, `4` GPS-snapped real `Parada Metropolitana` stations).

Every run executes a **15-minute warm-up `[0, 900s)`**, a **1-hour measured morning rush `[900, 4500s)`**, and a **20-minute clean drain `[4500, 5700s]`** across **10 deterministic seeds (`42..51` = 80 simulations total)**. Delays include full `departDelay` (vertical queues). Per-seed rows live in [`results/runs.csv`](../results/runs.csv); 10-seed means, standard deviations, and 95% Student-t confidence intervals live in [`results/summary.json`](../results/summary.json).

---

## Summary Ledger (`Demonstrated (Uncalibrated Simulation)` · 80 Runs · 0 Unfinished · 79/80 Runs 0 Junction Collisions)

Measured trips fixed identically across `EXP-00..05`: `2,273` (`1,940` cars incl. ~17% turning off, `86` Corredor ABD trunk buses on routes `285/286/287/287PIR/287UBUS`, `7` mixed avenue route-196 buses, `240` pedestrians). `EXP-06` & `EXP-07` scale cars `1.25×` (`2,758` trips) as a **paired matched-demand control/intervention**.

| ID | Role | Trips | Unweighted Veh-Hr (`mean ± 95% CI`) | Δ Veh-Hr (`vs ref`) | Person-Hr `Low / Mid / High` (`40-25 / 70-40 / 110-60`) | ABD Speed `NB / SB` (`km/h`) | Car Trip `NB / SB` (`s`) | Cross Max Q (`veh`) | Ped Wait (`s`) | TSP (`OK / Blk`) | Telep / Coll (`mean`) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **EXP-00** | Hypothetical Control | 2,273 | `92.7 ± 2.1` | `0.0%` | `315 / 435 / 594` | `20.9 / 15.1` | `430 / 403` | `28.9` | `38.5` | `0 / 0` | `0.0 / 0.0` |
| **EXP-01** | Realistic Spillover Control (`+15s` main / `−15s` cross, ABD concurrent) | 2,273 | `81.7 ± 1.5` | `-11.8%` | `289 / 403 / 555` (`-7.2%` mid) | `20.6 / 16.1` | `386 / 381` | **`32.4` (`+12.1%`)** | **`41.2` (`+7.0%`)** | `0 / 0` | `0.0 / 0.0` |
| **EXP-02** | One-Way NB Green Wave (`40 km/h`, verified `+travel_t % 120`) | 2,273 | `62.6 ± 2.5` | **`-32.4%`** | `247 / 351 / 489` (`-19.3%` mid) | `20.1 / 18.7` | `335 / 319` | `25.4` (`-12.1%`) | `38.1` | `0 / 0` | `0.2 / 0.0` |
| **EXP-03** | Bidirectional Balanced Wave (`38 km/h`, MAXBAND-style) | 2,273 | `63.9 ± 3.1` | `-31.0%` | `266 / 382 / 536` (`-12.2%` mid) | `19.8 / 17.3` | `363 / 293` | `26.1` (`-9.7%`) | `38.5` | `0 / 0` | `0.2 / 0.0` |
| **EXP-04** | NB Wave + CONTRAN-Safe Queue-Guarded `ABD-TSP` | 2,273 | `59.4 ± 2.3` | `-35.9%` | `242 / 347 / 486` (`-20.2%` mid) | `20.1 / 18.7` | `319 / 312` | `27.3` (`-5.5%`) | `39.0` | `128 / 1.4` | `0.1 / 0.1` |
| **EXP-05** | Peak-Out Stagger (15% Core-Peak Cars to Shoulders) + Wave + TSP | 2,273 | **`48.7 ± 1.1`** | **`-47.4%`** | **`213 / 309 / 437` (`-29.0%` mid)** | `20.0 / 20.4` | **`289 / 283`** | `27.0` (`-6.6%`) | `39.7` | `126 / 2.1` | `0.0 / 0.0` |
| **EXP-06** | Saturation Stress Control (`1.25×` Car Demand, Unsynced) | 2,758 | `189.9 ± 6.2` | `0.0%` (`EXP-06`) | `532 / 697 / 916` | `20.8 / 11.1` | `604 / 546` | `40.4` | `39.4` | `0 / 0` | `0.2 / 0.0` |
| **EXP-07** | Saturation Stress Intervention (`1.25×` Car Demand, Wave + TSP) | 2,758 | `149.5 ± 5.7` | **`-21.2%`** (`vs EXP-06`) | `435 / 577 / 768` (`-17.1%`) | `20.1 / 13.5` | `495 / 444` | `43.3` | `38.8` | `128 / 0.9` | `0.0 / 0.0` |

---

## Major Bugs Caught by Independent Adversarial Review & Fixed in `v0.3`

An independent read-only review (Claude Opus 5.5) of `v0.2` uncovered **7 critical and 8 serious flaws** — all recorded transparently and fixed in `v0.3`:

1. **Reversed SUMO offset sign (`C1`):** `v0.2` computed `offset = (-travel_t) % C`, which produced a **southbound** wave while claiming an NB wave. Fixed to `offset = (+travel_t) % C` and guarded by a live SUMO TraCI progression-direction test (`test_green_wave_offset_direction_verified_live_in_traci`).
2. **Junction foe conflicts & missing pedestrian clearance (`C4`, `C5`, `C6`):** Running SUMO with `--collision.check-junctions true` caught a car-pedestrian collision at `S07`, a bus-bay rear-bumper overhang clip at `S03`, a `G/G` conflict at `S05` (ABD NB link 21 vs SB links 4/5), and permanently-red links at `S08`. Replaced hand-crafted stages with a **DSATUR zero-foe 100%-coverage stage builder**, CONTRAN Vol. V walk (`>= 6s`) + Flashing Don't Walk clearance (`ceil(L / 1.1)`), `6s` intergreen (`3s` yellow + `3s` all-red), and `62m` bus-bay setbacks on long blocks (`>= 80m`). Result: `0` car-pedestrian collisions across all 80 runs, `79/80` runs with `0` junction collisions (`1` single event in `EXP-04 seed 49`), and `0` unfinished trips in `80/80` runs.
3. **Occupancy sensitivity & unweighted reporting (`C2`):** `v0.2`'s headline person-hours index was 76–88% driven by a single `110` pax assumption on every trolleybus. `v0.3` leads with **unweighted vehicle-hours lost by mode & direction** alongside 3 directional occupancy tiers (`40/25`, `70/40`, `110/60` pax NB/SB).
4. **Honest controls & null findings (`S1`, `S2`, `S7`):** Removed `v0.2`'s contrived `16s`-starved ABD strawman (`EXP-01`), added a paired `1.25×` unsynced control (`EXP-06`), upgraded to `10` seeds with 95% CIs, removed all story-fitted outcome assertions from `tests/test_simulation.py`, and honestly report that under strict CONTRAN ped floors `EXP-04` (TSP) overlaps `EXP-02` (passive wave) on person-hours.
5. **Strict GTFS filtering & real station coordinates (`S4`, `S5`):** Filtered out off-avenue routes (`366, 151, 027EX1`) leaving the `6` true Av. Pereira Barreto / Corredor ABD routes (`285, 286, 287, 287PIR, 287UBUS, 196`) and snapped stops directly to the 4 real `Parada Metropolitana` stations (`Pilar, Estela, Gilda, Paraíso`).
6. **Honest baseline framing & removal of unsourced quotes (`C3`, `C7`, `S3`, `S6`, `S8`):** Renamed `EXP-00` to "Hypothetical Unsynced Reference", removed all "calibrated" / "100% real" / "0 collisions" / "R$ 0" / unsourced mayor-attribution language, included `departDelay`, excluded boarding buses from ABD signal-queue counts, and labeled the canvas diagram as an illustrative schematic.
