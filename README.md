# Santo André Traffic Lab — Av. Pereira Barreto & Corredor ABD (`v0.5`)

**An open, reproducible Eclipse SUMO methodology demo testing signal coordination, CONTRAN-compliant transit priority, and isolated vs. combined partial peak-hour staggering along Av. Pereira Barreto & Corredor ABD — awaiting real DET counts (`e-SIC #12001820269`) for field calibration.**

Built as a seed project for [Tokens4Humanity Discussion #2 (Traffic)](https://github.com/orgs/Tokens4Humanity/discussions/2), and iteratively hardened through **`v0.3`**, **`v0.4`**, and **`v0.5`** across three independent read-only adversarial reviews by Claude Opus 5.5.

- **Interactive Viewer (Live):** [Português (`PT-BR`)](https://patrickpassosb.github.io/santo-andre-traffic/web/?lang=pt) · [English (`EN`)](https://patrickpassosb.github.io/santo-andre-traffic/web/?lang=en)

![Santo André Traffic Lab interactive viewer (v0.5)](docs/figures/web-desktop.png)

## Scope & Epistemic Boundaries

> **Methodology demo — NOT field-ready signal prescriptions.** Every percentage below is measured against a **hypothetical unsynced reference plan (`150s` cycle, `offset = 0s`, assumed splits)** using **uncalibrated** car/pedestrian volume assumptions. Official LAI/e-SIC request **`12001820269`** (filed `2026-12-26`, due **`2027-01-26`**) requests Prefeitura de Santo André's 51 PlanMob count stations, enforcement sensor series, and live signal timing sheets so this pipeline can be calibrated to field reality.

- **Observed:** OpenStreetMap road geometry (`2,625` edges, including **25 continuous pure `Corredor ABD` NB busway edges**; *note: OSM maps the central ABD median one-way NB north of `S08`, so SB trunk buses run in mixed car lanes in this simulation*), `9` active signalized intersections (`S01..S09`, noting `S04` is a mid-block pedestrian signal and `S10` is an uncontrolled 2-link end node), and strictly filtered **ARTESP GTFS** weekday `07:00–08:00` bus schedules (**6 routes** stopping directly on Av. Pereira Barreto / Corredor ABD: trunk `285, 286, 287, 287PIR, 287UBUS` + mixed `196`, `93` departures/h) with GPS-snapped real stations (**Parada Metropolitana Pilar, Estela, Gilda, Paraíso**).
- **UNCALIBRATED ASSUMPTION (Pending DET e-SIC `12001820269`):** Car (`1,940/h`, including `1/6 ≈ 16.7%` of corridor cars exiting directly onto side streets across 5 junctions and `760/h` cross-street cars across 7 signalized junctions) and pedestrian (`240/h`, `30/h` at each of all **8 pedestrian-signalized intersections** `S01, S03..S09` on TraCI-verified pure-signalized crossing routes with **0 unsignalized crossings**) volumes, live signal phasing, Corredor ABD propulsion mix, and directional occupancy weights (reported across **3 sensitivity tiers**: `low 40/25`, `mid 70/40`, `high 110/60` pax NB/SB, always alongside **unweighted vehicle-hours**).
- **Safety & Signal Modeling Rigor (`v0.5`):** Every generated `150s` plan is statically verified against SUMO's junction foe matrix (**0 `G/G` conflicts**, **100% of links served**), enforces **CONTRAN Vol. V** pedestrian walk (`>= 6s`) + mandatory Flashing Don't Walk clearance (`ceil(L / 1.1 m/s)`), **standard ITE `(W + 4.5) / 11.0` red clearance** (without subtracting yellow) + uniform `10.0s` minimum vehicle green across all stages, and a `3s` leading internal-pocket clearance (`internal_flush`) on joined clusters (`S08`). Runs use 100% pure Common Random Numbers (identical bus dwells, pedestrian departures, and individual vehicle route/turn assignments per seed) and `--collision.check-junctions true` across **20 committed seeds (`42..61` = 180 runs)**: **`140/140` committed normal runs (`EXP-00..06`) finish with `0` teleports and `0` collisions** (`0` unfinished in `180/180`). On an additional **70-run unseen holdout (`seeds 62..71`, `EXP-00..06`)**, `69/70` runs were completely clean and **`210/210` normal runs across all 30 seeds had `0` junction collisions, `0` car-pedestrian collisions, and `0` deadlock teleports** (`1` low-speed `5 cm` mid-block Krauss car-following nudge in `EXP-02 s67` on `937383964#4_1`, disclosed). *(SUMO telemetry is not a real-world traffic safety certification.)*

## Main Findings (`v0.5` · 20 Seeds `42..61` · Paired 95% CIs · 180 Runs · 0/140 Committed Normal Tele/Coll)

Identical road network and identical measured rush-hour trips (`2,273` trips: `1,940` cars, `86` Corredor ABD trunk buses, `7` mixed route-196 buses, `240` pedestrians) across `EXP-00..06`. `EXP-08` is evaluated against its **matched `1.25×` demand control `EXP-07`**.

| Experiment | Trips | Unweighted Vehicle-Hours Lost (`mean ± 95% CI`) | Person-Hours Lost (`Low / Mid / High Occ`) | Corredor ABD Speed (`NB Pure / SB Mixed*`) | Main Car Trip (`NB / SB`) | Cross Max Q (`veh`) | Ped Wait (`s`, 8 pure sigs) | SUMO `Tele / Coll` (`mean/run`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **EXP-00** Hypothetical Unsynced Reference (`150s`, `offset=0s`) | 2,273 | `131.5 ± 4.2` (ref) | `418 / 564 / 758` (ref) | `19.5 / 13.8 km/h` | `596s / 393s` | `37.0` | `64.6s` | `0.00 / 0.00` |
| **EXP-01** Realistic Car-Favor Split (`+15s` main / `−15s` cross, ABD concurrent) | 2,273 | `95.1 ± 3.4` (`-27.7%`) | `311 / 424 / 575` (`-24.7%`) | `20.8 / 16.0 km/h` | `441s / 345s` | **`39.6` (`+7.0%`)** | **`69.5s` (`+7.5%`)** | `0.00 / 0.00` |
| **EXP-02** Sign-Fixed 40 km/h NB Green Wave (fair splits) | 2,273 | `99.2 ± 3.6` (`-24.6%`) | **`307 / 413 / 554` (`-26.7%`)** | **`20.9 / 17.0 km/h`** *(`+7.4%` NB)* | `484s / 327s` | **`34.5` (`-6.6%`)** | `65.3s` (`+1.1%`, null) | `0.00 / 0.00` |
| **EXP-03** Bidirectional Balanced Wave (`38 km/h`, MAXBAND-style) | 2,273 | `121.1 ± 2.8` (`-7.9%`) | `351 / 469 / 626` (`-16.7%`) | `18.4 / 19.9 km/h` | `647s / 282s` | `36.2` (`-2.0%`) | `65.2s` (`+0.9%`) | `0.00 / 0.00` |
| **EXP-04** NB Wave + CONTRAN-Safe Queue-Guarded `ABD-TSP` | 2,273 | `91.7 ± 4.1` (`-30.2%`) | `289 / 391 / 527` (`-30.7%`) | `20.8 / 17.7 km/h` *(no NB gain vs EXP-02)* | `458s / 310s` | `35.0` (`-5.5%`) | `67.8s` (`+4.9%`) | `0.00 / 0.00` |
| **EXP-05** Partial Stagger Alone (`15%` core-peak corridor ≈ `9.9%` corridor, unsynced) | 2,273 | `102.8 ± 1.5` (`-21.8%`) | `361 / 500 / 686` (`-11.3%`) | `19.5 / 14.4 km/h` | `457s / 371s` | `37.1` (`+0.3%`) | `64.2s` (`-0.7%`) | `0.00 / 0.00` |
| **EXP-06** Combined Partial Stagger + NB Wave + `ABD-TSP` | 2,273 | **`63.7 ± 2.4` (`-51.6%`)** | **`242 / 341 / 474` (`-39.5%`)** | **`20.9 / 18.1 km/h`** *(`+7.4%` NB)* | **`314s / 296s`** | `34.9` (`-5.7%`) | `68.0s` (`+5.1%`) | `0.00 / 0.00` |
| **EXP-07** Saturation Stress Control (`1.25×` Car Demand, Unsynced) | 2,758 | `262.6 ± 4.3` (ref) | `655 / 833 / 1070` (ref) | `19.5 / 11.2 km/h` | `907s / 496s` | `48.5` | `66.1s` | `0.15 / 0.15` |
| **EXP-08** Saturation Stress Intervention (`1.25×` Car Demand, Wave + TSP) | 2,758 | `211.1 ± 4.7` (`-19.6%` vs `EXP-07`) | `508 / 642 / 820` (`-22.9%`) | `21.0 / 13.5 km/h` *(`+7.9%` NB)* | `766s / 401s` | `46.2` (`-4.5%`, null) | `68.5s` (`+3.7%`) | `0.15 / 0.05` |

*\*OSM mapping caveat (`SB Mixed`): OpenStreetMap currently maps the central Corredor ABD median as one-way NB north of `S08`, so SB trunk buses share car lanes in this simulation. SB speed changes therefore reflect mixed car-lane congestion, not a segregated busway (the real Corredor ABD has a southbound busway).*

### Key Takeaways & Paired Per-Seed Findings (`20` Seeds `42..61`, Pure Common Random Numbers)

1. **Fair coordination wins on people and side streets; green-stealing trades them off (`EXP-02` vs `EXP-01`):** Under a `150s` cycle with full ITE red clearance, shifting `+15s` from cross-streets (`EXP-01`) cuts unweighted vehicle-hours slightly further than passive coordination (`−27.7%` vs `−24.6%`), **but** trails `EXP-02` on person-hours across all three occupancy tiers (`424` vs `413 h` mid) while worsening cross-street max queues (**`+7.0%`**) and pure-signalized pedestrian waits (**`+7.5%`**, `+4.9s`). Fair coordination (`EXP-02`) speeds up segregated NB Corredor ABD buses (**`19.5 → 20.9 km/h`, `+7.4%`**), cuts person-hours **`−26.7%`**, lowers cross-street queues (**`−6.6%`**), and leaves pedestrian wait unchanged (`+0.7 ± 1.8s`, null).
2. **Coordination alone beats partial staggering alone — and the two are strongly complementary (`EXP-02` vs `EXP-05` vs `EXP-06`):** Shifting **`15%` of core-peak corridor departures** (`117` cars ≈ `9.9%` of corridor cars; leaves a realistic residual peak `[144, 172, 182, 142]` NB vs `[112, 203, 214, 111]` before; cross-street cars untouched; institutional achievability not modeled) alone (`EXP-05`) cuts vehicle-hours `−21.8%` and person-hours `−11.3%`. In direct 20-seed paired comparison (`EXP-02` vs `EXP-05`), **coordination alone beats partial staggering alone** on vehicle-hours (`−3.6 ± 3.2 h`, significant), person-hours (**`−87.3 ± 11.0 h`, `−17.4%`**), segregated NB ABD speed (**`+1.45 ± 0.12 km/h`**), and cross-street queues (**`−6.9%`**). Combining both (`EXP-06` vs `EXP-04`) is strongly complementary: adding partial stagger on top of Wave + TSP cuts another **`−28.1 ± 3.2 h` (`−30.6%`)** vehicle-hours and **`−49.5 ± 8.1 h` (`−12.7%`)** person-hours with zero cross-street or pedestrian penalty, reaching **`−51.6%` veh-h / `−39.5%` pax-h** overall.
3. **Active TSP delivers no speed gain to segregated NB Corredor ABD buses (`EXP-04` vs `EXP-02`):** Across 20 seeds, paired `EXP-04` vs `EXP-02` confirms **no speed gain for segregated NB Corredor ABD** (`−0.09 ± 0.13 km/h`, null). TSP acts as a bus-triggered main-street green extension that trims vehicle-hours (`−7.4 ± 2.0 h`, `−7.5%`) and mid-occupancy person-hours (`−22.3 ± 9.2 h`, `−5.4%` — driven by cars and mixed-lane SB buses, not segregated NB buses) while adding `+2.5 ± 0.5 s` (`+3.8%`) to pedestrian waiting time and leaving cross-street queues statistically flat (`+0.4 ± 0.4` veh, null).
4. **Honest NB vs. SB trade-off (`EXP-02` vs `EXP-03`):** The bidirectional `38 km/h` wave (`EXP-03`) yields the fastest SB cars (`282s`, `−28%`) but slows NB cars (`647s`) and segregated NB ABD (`18.4 km/h`), trailing `EXP-02` substantially on total vehicle-hours (`121.1` vs `99.2 h`) and person-hours (`469` vs `413 h`).
5. **Saturation ceiling (`EXP-07` vs `EXP-08`):** Under `+25%` car demand, Wave + TSP cushions delay by **`−19.6%` veh-h** (`262.6 → 211.1 h`, paired `−51.5 ± 2.6 h`) and **`−22.9%` pax-h** vs. its matched `1.25×` unsynced control while keeping segregated NB Corredor ABD at `21.0 km/h` (`+7.9%`) and cross-street queues flat (`−4.5%`, null) — yet total delay remains **`+61%` worse** than `EXP-00`.

## Quickstart & Reproduction

Requires Python 3.12+ and [`uv`](https://docs.astral.sh/uv/) (no `sudo`; `eclipse-sumo` installs as a PyPI wheel):

```bash
uv sync
uv run python scripts/fetch_real_data.py     # Download OSM XML & strict ARTESP GTFS (SHA-256 logged)
uv run python scripts/build_network.py       # Export topology, foes, via/crossing lengths, TraCI-verified ped routes & GTFS stops
uv run python -m src.run_experiments         # Run EXP-00..08 across 20 seeds 42..61 (180 runs)
uv run python scripts/export_web_data.py     # Refresh web/data.js
uv run pytest -q && uv run python scripts/verify_experiments.py
```

## License

Code and documentation are licensed under [Apache-2.0](LICENSE). See [NOTICE](NOTICE) for open data attributions (OpenStreetMap ODbL, ARTESP GTFS, Prefeitura de Santo André PlanMob).
