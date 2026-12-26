# Santo André Traffic Lab — Av. Pereira Barreto & Corredor ABD (`v0.3`)

**An open, reproducible Eclipse SUMO methodology demo testing signal coordination, CONTRAN-compliant transit priority, and peak-hour demand staggering along Av. Pereira Barreto & Corredor ABD — awaiting real DET counts (`e-SIC #12001820269`) for field calibration.**

Built as a seed project for [Tokens4Humanity Discussion #2 (Traffic)](https://github.com/orgs/Tokens4Humanity/discussions/2), and heavily refactored in **`v0.3`** following an independent adversarial review that caught an offset sign bug, missing pedestrian clearance, junction foe conflicts, and overstated baseline claims in v0.2.

- **Interactive Viewer (Live):** [Português (`PT-BR`)](https://patrickpassosb.github.io/santo-andre-traffic/web/?lang=pt) · [English (`EN`)](https://patrickpassosb.github.io/santo-andre-traffic/web/?lang=en)

![Santo André Traffic Lab interactive viewer (v0.3)](docs/figures/web-desktop.png)

## Scope & Epistemic Boundaries

> **Methodology demo — NOT field-ready signal prescriptions.** Every percentage below is measured against a **hypothetical unsynced reference plan (`offset = 0s`, assumed splits)** using **uncalibrated** car/pedestrian volume assumptions. Official LAI/e-SIC request **`12001820269`** (filed `2026-12-26`, due **`2027-01-26`**) requests Prefeitura de Santo André's 51 PlanMob count stations and live signal timing sheets so this pipeline can be calibrated to field reality.

- **Observed:** OpenStreetMap road geometry (`2,625` edges, including **25 continuous pure `Corredor ABD` NB busway edges**), `9` active signalized intersections (`S01..S09`, noting `S04` is a mid-block pedestrian crossing and `S10` is an uncontrolled 2-link end node), and strictly filtered **ARTESP GTFS** weekday `07:00–08:00` bus schedules (**6 routes** stopping directly on Av. Pereira Barreto / Corredor ABD: trunk `285, 286, 287, 287PIR, 287UBUS` + mixed `196`, `93` departures/h) with GPS-snapped real stations (**Parada Metropolitana Pilar, Estela, Gilda, Paraíso**).
- **UNCALIBRATED ASSUMPTION (Pending DET e-SIC `12001820269`):** Car (`1,940/h`, ~17% turning off onto cross-streets) and pedestrian (`240/h`) volumes, live signal phasing, Corredor ABD vehicle propulsion mix, and directional occupancy weights (reported across **3 sensitivity tiers**: `low 40/25`, `mid 70/40`, `high 110/60` pax NB/SB, always alongside **unweighted vehicle-hours**).
- **Safety & Signal Modeling Rigor (`v0.3`):** Every generated 120s plan is statically verified against SUMO's junction foe matrix (**0 `G/G` conflicts**, **100% of links served**), enforces **CONTRAN Vol. V** pedestrian walk (`>= 6s`) + Flashing Don't Walk clearance (`ceil(L / 1.1 m/s)`), verifies Green Wave offset direction live in TraCI, includes a 15-min warm-up + `departDelay`, and runs with `--collision.check-junctions true` across **10 seeds (`42..51` = 80 runs)**. *(SUMO junction-check telemetry is not a real-world traffic safety certification.)*

## Main Findings (`v0.3` · 10 Seeds `42..51` · 95% CIs · 80 Runs · 0 Unfinished Trips)

Identical road network and identical measured rush-hour trips (`2,273` trips: `1,940` cars, `86` Corredor ABD trunk buses, `7` mixed route-196 buses, `240` pedestrians) across `EXP-00..05`. `EXP-07` is evaluated against its **matched `1.25×` demand control `EXP-06`**.

| Experiment | Trips | Unweighted Vehicle-Hours Lost (`mean ± 95% CI`) | Person-Hours Lost (`Low / Mid / High Occ`) | Corredor ABD Speed (`NB Pure / SB Mixed`) | Main Car Trip (`NB / SB`) | Cross Max Q (`veh`) | Ped Wait (`s`) | SUMO `Tele / Coll` (`mean/run`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **EXP-00** Hypothetical Unsynced Reference (`offset=0s`) | 2,273 | `92.7 ± 2.1` (ref) | `315 / 435 / 594` (ref) | `20.9 / 15.1 km/h` | `430s / 403s` | `28.9` | `38.5s` | `0.0 / 0.0` |
| **EXP-01** Realistic Car-Favor Split (`+15s` main / `−15s` cross, ABD kept concurrent) | 2,273 | `81.7 ± 1.5` (`-11.8%`) | `289 / 403 / 555` (`-7.2%`) | `20.6 / 16.1 km/h` | `386s / 381s` | **`32.4` (`+12.1%`)** | **`41.2s` (`+7.0%`)** | `0.0 / 0.0` |
| **EXP-02** Sign-Fixed 40 km/h NB Green Wave (fair CONTRAN splits) | 2,273 | **`62.6 ± 2.5` (`-32.4%`)** | `247 / 351 / 489` (`-19.3%`) | `20.1 / 18.7 km/h` *(`-4.0%` NB / `+24.3%` SB)* | `335s / 319s` | `25.4` (`-12.1%`) | `38.1s` | `0.2 / 0.0` |
| **EXP-03** Bidirectional Balanced Wave (`38 km/h`, MAXBAND-style) | 2,273 | `63.9 ± 3.1` (`-31.0%`) | `266 / 382 / 536` (`-12.2%`) | `19.8 / 17.3 km/h` | `363s / 293s` | `26.1` (`-9.7%`) | `38.5s` | `0.2 / 0.0` |
| **EXP-04** NB Wave + CONTRAN-Safe Queue-Guarded `ABD-TSP` | 2,273 | `59.4 ± 2.3` (`-35.9%`) | `242 / 347 / 486` (`-20.2%`) | `20.1 / 18.7 km/h` | `319s / 312s` | `27.3` (`-5.5%`) | `39.0s` | `0.1 / 0.1` |
| **EXP-05** Peak-Out Stagger (15% Core-Peak Cars to Shoulders) + Wave + TSP | 2,273 | **`48.7 ± 1.1` (`-47.4%`)** | **`213 / 309 / 437` (`-29.0%`)** | `20.0 / 20.4 km/h` *(`+35.1%` SB)* | **`289s / 283s`** | `27.0` (`-6.6%`) | `39.7s` | `0.0 / 0.0` |
| **EXP-06** Saturation Stress Control (`1.25×` Car Demand, Unsynced) | 2,758 | `189.9 ± 6.2` (ref) | `532 / 697 / 916` (ref) | `20.8 / 11.1 km/h` | `604s / 546s` | `40.4` | `39.4s` | `0.2 / 0.0` |
| **EXP-07** Saturation Stress Intervention (`1.25×` Car Demand, Wave + TSP) | 2,758 | `149.5 ± 5.7` (`-21.2%` vs `EXP-06`) | `435 / 577 / 768` (`-17.1%`) | `20.1 / 13.5 km/h` | `495s / 444s` | `43.3` | `38.8s` | `0.0 / 0.0` |

### Key Takeaways & Honest Trade-Offs
1. **Coordination beats green-stealing cleanly (`EXP-02` vs `EXP-01`):** Reallocating `+15s` from cross-streets (`EXP-01`) only cut unweighted vehicle-hours by **−11.8%** while worsening cross-street queues (**+12.1%**) and pedestrian waits (**+7.0%**). Fair signal coordination (`EXP-02`) cut unweighted vehicle-hours by **−32.4%** (and person-hours by **−18% to −22%** across all 3 occupancy assumptions) while lowering cross-street queues (**−12.1%**).
2. **Real directional & station-dwell trade-off (`EXP-02`):** A `40 km/h` progression wave is tuned for non-stopping cars (`−22%` NB, `−21%` SB) and mixed-lane SB buses (`+24%`), while dedicated NB Corredor ABD buses dip slightly (**20.9 → 20.1 km/h, −4.0%**) because they dwell `16–28s` at 4 stations (`Pilar, Estela, Gilda, Paraíso`).
3. **CONTRAN pedestrian floors bound active TSP (`EXP-04` vs `EXP-02`):** Once strict CONTRAN Vol. V pedestrian walk + clearance minimums are honored on a 120s cycle, adding cycle-locked queue-guarded `ABD-TSP` gives only a small incremental gain over passive coordination (`347` vs `351` person-hours — overlapping 95% CIs) and nudges cross queues up slightly (`25.4 → 27.3`). Passive coordination captures nearly the entire signal-timing benefit.
4. **Demand-flattening dominates pure signal timing (`EXP-05`):** Shifting 15% of core-peak car departures cleanly into the morning shoulders cuts unweighted vehicle-hours by **−47.4%** (`±1.1h` 95% CI) and person-hours by **−29.0%**.
5. **Saturation ceiling (`EXP-06` vs `EXP-07`):** Under `+25%` car demand, coordination + TSP cushions delay by **−21.2%** vs. its matched `1.25×` unsynced control (`189.9 → 149.5` veh-h), yet remains **+61% worse** than `EXP-00`. NB Corredor ABD speed stays near `20.1–20.8 km/h` as a direct model property of physical lane segregation.

## Quickstart & Reproduction

Requires Python 3.12+ and [`uv`](https://docs.astral.sh/uv/) (no `sudo`; `eclipse-sumo` installs as a PyPI wheel):

```bash
uv sync
uv run python scripts/fetch_real_data.py     # Download OSM XML & strict ARTESP GTFS (SHA-256 logged)
uv run python scripts/build_network.py       # Export topology, foes, crossing lengths & snapped GTFS stops
uv run python -m src.run_experiments         # Run EXP-00..07 across 10 seeds 42..51 (80 runs)
uv run python scripts/export_web_data.py     # Refresh web/data.js
uv run pytest -q && uv run python scripts/verify_experiments.py
```

## License

Code and documentation are licensed under [Apache-2.0](LICENSE). See [NOTICE](NOTICE) for open data attributions (OpenStreetMap ODbL, ARTESP GTFS, Prefeitura de Santo André PlanMob).
