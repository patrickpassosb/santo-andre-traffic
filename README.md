# Santo André Traffic Lab — Av. Pereira Barreto & Corredor ABD (`v0.4`)

**An open, reproducible Eclipse SUMO methodology demo testing signal coordination, CONTRAN-compliant transit priority, and isolated vs. combined peak-hour demand staggering along Av. Pereira Barreto & Corredor ABD — awaiting real DET counts (`e-SIC #12001820269`) for field calibration.**

Built as a seed project for [Tokens4Humanity Discussion #2 (Traffic)](https://github.com/orgs/Tokens4Humanity/discussions/2), and iteratively hardened through **`v0.3`** and **`v0.4`** across two independent read-only adversarial reviews by Claude Opus 5.5.

- **Interactive Viewer (Live):** [Português (`PT-BR`)](https://patrickpassosb.github.io/santo-andre-traffic/web/?lang=pt) · [English (`EN`)](https://patrickpassosb.github.io/santo-andre-traffic/web/?lang=en)

![Santo André Traffic Lab interactive viewer (v0.4)](docs/figures/web-desktop.png)

## Scope & Epistemic Boundaries

> **Methodology demo — NOT field-ready signal prescriptions.** Every percentage below is measured against a **hypothetical unsynced reference plan (`offset = 0s`, assumed CONTRAN splits)** using **uncalibrated** car/pedestrian volume assumptions. Official LAI/e-SIC request **`12001820269`** (filed `2026-12-26`, due **`2027-01-26`**) requests Prefeitura de Santo André's 51 PlanMob count stations, enforcement sensor series, and live signal timing sheets so this pipeline can be calibrated to field reality.

- **Observed:** OpenStreetMap road geometry (`2,625` edges, including **25 continuous pure `Corredor ABD` NB busway edges**; *note: OSM maps the central ABD median one-way NB north of `S08`, so SB trunk buses run in mixed car lanes in this model*), `9` active signalized intersections (`S01..S09`, noting `S04` is a mid-block pedestrian signal and `S10` is an uncontrolled 2-link end node), and strictly filtered **ARTESP GTFS** weekday `07:00–08:00` bus schedules (**6 routes** stopping directly on Av. Pereira Barreto / Corredor ABD: trunk `285, 286, 287, 287PIR, 287UBUS` + mixed `196`, `93` departures/h) with GPS-snapped real stations (**Parada Metropolitana Pilar, Estela, Gilda, Paraíso**).
- **UNCALIBRATED ASSUMPTION (Pending DET e-SIC `12001820269`):** Car (`1,940/h`, including `1/6 ≈ 16.7%` of corridor cars exiting directly onto side streets across 5 junctions and `760/h` cross-street cars across 7 signalized junctions) and pedestrian (`240/h`, `30/h` at each of all **8 pedestrian-signalized intersections** `S01, S03..S09` including `S04`) volumes, live signal phasing, Corredor ABD propulsion mix, and directional occupancy weights (reported across **3 sensitivity tiers**: `low 40/25`, `mid 70/40`, `high 110/60` pax NB/SB, always alongside **unweighted vehicle-hours**).
- **Safety & Signal Modeling Rigor (`v0.4`):** Every generated 120s plan is statically verified against SUMO's junction foe matrix (**0 `G/G` conflicts**, **100% of links served**), enforces **CONTRAN Vol. V** pedestrian walk (`>= 6s`) + Flashing Don't Walk clearance (`ceil(L / 1.1 m/s)`) + a via-length all-red heuristic (`max(3s, ceil(via_len / 11 m/s) - 3s)` derived from `netconvert`'s internal-lane lengths), verifies Green Wave offset direction live in TraCI, and runs with Common Random Numbers (CRN) and `--collision.check-junctions true` across **10 committed seeds (`42..51` = 90 runs)**. Committed normal runs (`EXP-00..06`) finish with `0/70` teleports and `0/70` collisions (`0` unfinished in `90/90`). **Fresh-seed disclosure:** an independent 70-run audit on fresh seeds (`52..61`, `EXP-00..06`) observed **1 collision + 1 teleport** (`EXP-01 seed 58`, a side-street car stuck inside wide joined junction `S03`; ~1.4% of runs), confirming the core findings hold across 20 seeds while rare joined-junction box-stalls remain possible. *(SUMO telemetry is not a real-world traffic safety certification.)*

## Main Findings (`v0.4` · 10 Committed Seeds `42..51` · Paired 95% CIs · 90 Runs · 0/70 Committed Normal Tele/Coll*)

Identical road network and identical measured rush-hour trips (`2,273` trips: `1,940` cars, `86` Corredor ABD trunk buses, `7` mixed route-196 buses, `240` pedestrians) across `EXP-00..06`. `EXP-08` is evaluated against its **matched `1.25×` demand control `EXP-07`**.

| Experiment | Trips | Unweighted Vehicle-Hours Lost (`mean ± 95% CI`) | Person-Hours Lost (`Low / Mid / High Occ`) | Corredor ABD Speed (`NB Pure / SB Mixed*`) | Main Car Trip (`NB / SB`) | Cross Max Q (`veh`) | Ped Wait (`s`, approx.**) | SUMO `Tele / Coll` (`mean/run`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **EXP-00** Hypothetical Unsynced Reference (`offset=0s`) | 2,273 | `109.3 ± 5.7` (ref) | `368 / 501 / 678` (ref) | `20.5 / 14.1 km/h` | `522s / 387s` | `27.9` | `58.6s` | `0.0 / 0.0` |
| **EXP-01** Realistic Car-Favor Split (`+15s` main / `−15s` cross, ABD concurrent) | 2,273 | `97.9 ± 6.3` (`-10.4%`) | `324 / 440 / 596` (`-12.1%`) | `20.8 / 15.7 km/h` | `487s / 357s` | **`30.9` (`+10.8%`)** | **`62.1s` (`+6.0%`)** | `0.0 / 0.0` |
| **EXP-02** Sign-Fixed 40 km/h NB Green Wave (fair CONTRAN splits) | 2,273 | **`73.3 ± 5.5` (`-32.9%`)** | `281 / 392 / 540` (`-21.8%`) | `20.2 / 17.4 km/h` *(`-1.4%` NB)* | `389s / 311s` | **`23.7` (`-15.1%`)** | `55.4s` (`-5.4%`) | `0.0 / 0.0` |
| **EXP-03** Bidirectional Balanced Wave (`38 km/h`, MAXBAND-style) | 2,273 | `87.8 ± 4.1` (`-19.6%`) | `322 / 446 / 611` (`-11.0%`) | `20.1 / 15.7 km/h` | `486s / 289s` | `23.6` (`-15.4%`) | `55.1s` (`-6.0%`) | `0.0 / 0.0` |
| **EXP-04** NB Wave + CONTRAN-Safe Queue-Guarded `ABD-TSP` | 2,273 | `67.6 ± 5.4` (`-38.2%`) | `277 / 392 / 545` (`-21.8%`) | **`20.0 / 17.1 km/h`** *(no ABD gain)* | `357s / 308s` | `24.6` (`-11.8%`) | `56.4s` (`-3.8%`) | `0.0 / 0.0` |
| **EXP-05** Peak-Out Stagger Alone (`15%` corridor cars ≈ `23%` core-peak, unsynced) | 2,273 | `82.7 ± 0.8` (`-24.3%`) | `285 / 394 / 539` (`-21.4%`) | `20.5 / 17.1 km/h` | `409s / 357s` | `27.8` (`-0.4%`) | `58.2s` (`-0.7%`) | `0.0 / 0.0` |
| **EXP-06** Combined Peak-Out Stagger + NB Wave + `ABD-TSP` | 2,273 | **`48.6 ± 0.8` (`-55.5%`)** | **`216 / 313 / 442` (`-37.5%`)** | `20.1 / 20.2 km/h` | **`286s / 276s`** | `24.9` (`-10.8%`) | `56.9s` (`-3.0%`) | `0.0 / 0.0` |
| **EXP-07** Saturation Stress Control (`1.25×` Car Demand, Unsynced) | 2,758 | `241.9 ± 8.1` (ref) | `632 / 809 / 1045` (ref) | `20.5 / 10.5 km/h` | `846s / 521s` | `39.1` | `56.5s` | `0.1 / 0.1` |
| **EXP-08** Saturation Stress Intervention (`1.25×` Car Demand, Wave + TSP) | 2,758 | `188.9 ± 6.6` (`-21.9%` vs `EXP-07`) | `510 / 661 / 862` (`-18.4%`) | `20.1 / 12.7 km/h` | `680s / 439s` | `37.0` (`-5.4%`) | `56.4s` (`-0.1%`) | `0.1 / 0.0` |

*\*OSM mapping caveat (`SB Mixed`): OpenStreetMap currently maps the central Corredor ABD median as one-way NB north of `S08`, so SB trunk buses share car lanes in this simulation. SB speed changes therefore reflect mixed car-lane congestion, not a segregated busway (the real Corredor ABD has a southbound busway). Safety note: `0/70` teleports/collisions applies to committed seeds `42..51`; an independent 70-run fresh-seed audit (`52..61`) saw `1/70` joined-junction collision (`EXP-01 s58` at `S03`).*
*\*\*Approximate pedestrian wait: routes cover all 8 pedestrian-signalized junctions, but TraCI tracing showed 2 of 4 `S09` routes walk on sidewalks without crossing a signalized crosswalk and 6 routes at `S03/S05/S08` also accumulate wait at nearby unsignalized crossings.*

### Key Takeaways & Paired Per-Seed Findings (`42..51`, Common Random Numbers)

1. **Fair signal coordination beats green-stealing cleanly (`EXP-02` vs `EXP-01`):** Reallocating `+15s` from cross-streets (`EXP-01`) cut unweighted vehicle-hours by only **−10.4%** (paired `−11.4 ± 3.7h`) while worsening cross-street queues (**+10.8%**) and pedestrian waits (**+6.0%**). Fair signal coordination (`EXP-02`) cut unweighted vehicle-hours by **−32.9%** (paired `−36.0 ± 3.5h`) and person-hours by **−21.8%** while lowering cross-street queues (**−15.1%**) and pedestrian waits (**−5.4%**).
2. **Coordination alone beats even upper-bound within-hour staggering — and the two are complementary (`EXP-02` vs `EXP-05` vs `EXP-06`):** Isolating demand staggering (`EXP-05`, moving `15%` of all corridor cars = `177` cars ≈ **`23%` of core-peak corridor departures** into the shoulders; cross-street cars untouched; institutional achievability not modeled) **removes the corridor's 30-min peak completely within the hour**, making `−24.3%` (`82.7h`) an **upper bound** for within-hour staggering. In direct paired comparison (`EXP-02` vs `EXP-05`), **NB signal coordination alone still outperforms staggering alone** by **`−9.4 ± 5.1` veh-h (`−11.4%`, significant; pooled 20-seed `−10.4 ± 3.9h`)** and lowers cross-street max queues by **`−4.1 ± 2.6` veh (`−14.7%`)**, while both tie on mid-occupancy person-hours (`392h` vs `394h`, paired `−1.9 ± 24.1h`, null). Combining both (`EXP-06` vs `EXP-04`) is sub-additive yet strongly complementary: adding stagger on top of Wave + TSP cuts another **`−18.9 ± 5.1` veh-h (`−28.0%`)** and **`−78.9 ± 26.5` pax-h (`−20.1%`)**, reaching **−55.5% veh-h / −37.5% pax-h** overall.
3. **Active TSP delivers no Corredor ABD bus-speed gain and an inconclusive person-hour effect (`EXP-04` vs `EXP-02`):** Paired `EXP-04` vs `EXP-02` shows **no Corredor ABD speed benefit** (`NB −0.13 ± 0.04 km/h`, `SB −0.31 ± 0.82 km/h` null) and a **small, inconclusive person-hour effect** (`−0.1 ± 16.7h` on seeds `42..51`; `−10.3 ± 10.6h` pooled across 20 seeds). Instead, TSP operates as a bus-triggered main-street green extension whose consistent benefit goes to NB cars (`389s → 357s`, `−5.7 ± 2.0` veh-h) while slightly raising cross-street queues (`+0.9 ± 0.5` veh) and pedestrian waits (`+0.9 ± 0.7s`). Passive coordination (`EXP-02`) captures the core signal-timing benefit without active TSP.
4. **Honest NB/SB directional trade-offs (`EXP-02` / `EXP-03`):** A `40 km/h` NB wave cuts car trip time by `−25%` NB and `−20%` SB, while segregated NB Corredor ABD speed stays flat to slightly slower (`20.5 → 20.2 km/h`, `−1.4%`). The bidirectional `38 km/h` wave (`EXP-03`) gives the fastest SB cars (`289s`, `−25%`) but trails `EXP-02` on total vehicle-hours (`87.8` vs `73.3h`) and person-hours (`446` vs `392h`).
5. **Saturation ceiling (`EXP-07` vs `EXP-08`):** Under `+25%` car demand, Wave + TSP cushions delay by **−21.9%** vs. its matched `1.25×` unsynced control (`241.9 → 188.9` veh-h, paired `−53.0 ± 5.5h`) with no statistically significant cross-street queue worsening (`39.1 → 37.0`, paired `−2.1 ± 3.5` null), yet total delay remains **+73% worse** than `EXP-00`. Segregated NB Corredor ABD speed stays near `20.1–20.5 km/h` as a direct model property of lane segregation.

## Quickstart & Reproduction

Requires Python 3.12+ and [`uv`](https://docs.astral.sh/uv/) (no `sudo`; `eclipse-sumo` installs as a PyPI wheel):

```bash
uv sync
uv run python scripts/fetch_real_data.py     # Download OSM XML & strict ARTESP GTFS (SHA-256 logged)
uv run python scripts/build_network.py       # Export topology, foes, via/crossing lengths & snapped GTFS stops
uv run python -m src.run_experiments         # Run EXP-00..08 across 10 seeds 42..51 (90 runs)
uv run python scripts/export_web_data.py     # Refresh web/data.js
uv run pytest -q && uv run python scripts/verify_experiments.py
```

## License

Code and documentation are licensed under [Apache-2.0](LICENSE). See [NOTICE](NOTICE) for open data attributions (OpenStreetMap ODbL, ARTESP GTFS, Prefeitura de Santo André PlanMob).
