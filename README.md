# Santo André Traffic Lab — Av. Pereira Barreto Corridor

**Can we cut rush-hour traffic jams without building a single new road?**

Open, reproducible Eclipse SUMO microscopic traffic simulation built as a seed project for [Tokens4Humanity Discussion #2 (Traffic)](https://github.com/orgs/Tokens4Humanity/discussions/2).

![Santo André Traffic Lab interactive viewer](docs/figures/web-desktop.png)

## Why Santo André (Av. Pereira Barreto)?

According to Santo André's official [PlanMob Executive Summary](https://web.santoandre.sp.gov.br/imgeditor/file/SMU/PlanMob%20Santo%20Andre%CC%81%20-%20Suma%CC%81rio%20Executivo%20(pg%20dupla%20-%20%20internet).pdf), only **22%** of the municipality's traffic signals are connected to a central traffic signal system (*central semafórica*) and only **10%** support real-time adjustment (39% are split across three separate third-party contractors). Offline coordinated timing and bus priority are directly applicable to the city's existing infrastructure without new road construction.

We model a **2.3–2.4 km** stretch of **Av. Pereira Barreto** (from Rua Caminho do Pilar / Av. Ramiro Colleoni south to Av. Lauro Gomes, **10 signalized intersections** + a **2-block cross-street buffer**) using:
- **Observed:** Real OpenStreetMap road geometry & signal nodes (`2,625` SUMO edges), real **ARTESP GTFS** weekday `07:00–08:00` bus schedules (`9` metropolitan routes, `105` scheduled departures, updated `2026-12-03`), and official PlanMob speed benchmarks (`18.30 km/h` Corredor ABD).
- **ASSUMPTION (Pending DET e-SIC counts):** Car (`1,940/h`) and pedestrian (`240/h`) volumes calibrated until Prefeitura de Santo André's DET releases raw hourly counts from its 51 PlanMob count stations (see ready-to-file e-SIC request in [`docs/SOURCES.md`](docs/SOURCES.md)).

## Main Findings (3 Seeds: 42, 43, 44 · 0 Teleports · 0 Collisions)

Exact same road network and identical total trip count (`2,285` trips/h) across `EXP-00` through `EXP-04`. Only `EXP-05` raises car demand by `+25%` (`2,770` trips) as a saturation stress test.

| Experiment | Trips | Person-Hours Lost (`car×1.3 + bus×45 + ped×1`) | Car Trip (s) | Car Stops | Bus Speed (km/h) | Cross-Street Max Queue | Cross Delay (s) | Ped Wait (s) | TSP (Grant / Blocked `<0.85` occ) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **EXP-00** Baseline (Unsynced 90s) | 2,285 | `452.5 ± 11.8` (ref) | `484.5` | `10.92` | `18.8` | `22.3` (ref) | `27.4` | `12.9` | `0 / 0` |
| **EXP-01** Naive Green Steal (+15s Main / −15s Cross) *[Negative Control]* | 2,285 | `208.4 ± 3.0` (`-53.9%`) | `292.1` | `3.03` | `24.4` | **`32.3` (`+44.8%`)** | **`48.3` (`+76.3%`)** | **`20.9` (`+62.3%`)** | `0 / 0` |
| **EXP-02** Coordinated Green Wave (40 km/h NB, fair splits) | 2,285 | `351.6 ± 16.0` (`-22.3%`) | `440.0` | `9.58` | `21.2` | `15.0` (`-32.8%`) | `28.3` | `13.2` | `0 / 0` |
| **EXP-03** Green Wave + Cycle-Preserving Queue-Guarded Bus TSP | 2,285 | `302.4 ± 13.8` (`-33.2%`) | `364.9` | `6.00` | `21.7` | `17.7` (`-20.9%`) | `30.4` | `14.8` | `183 / 37` |
| **EXP-04** Staggered Peak (±15 min, 15% cars) + GW + TSP | 2,285 | **`278.6 ± 35.4` (`-38.4%`)** | **`321.7`** | **`4.11`** | **`21.9`** | `18.3` (`-17.9%`) | `30.6` | `15.3` | `180 / 37` |
| **EXP-05** Saturation Stress Test (1.25× Car Demand) *[Physics Ceiling]* | 2,770 | **`524.3 ± 19.2` (`+15.9%`)** | `538.7` | `14.59` | `18.5` | `21.0` | `33.5` | `14.1` | `182 / 37` |

### What Worked — and What Failed
- **Negative Result #1 (`EXP-01` Spillover Trap):** Stealing 15s from cross-streets makes Av. Pereira Barreto look dramatically faster, but increases cross-street max queues by **+44.8%**, cross-street delay by **+76.3%**, and pedestrian crossing wait by **+62.3%**. Measuring only the main avenue would falsely claim the jam disappeared.
- **What Actually Worked (`EXP-02` → `EXP-04`):** Keeping fair cross-street splits and adding 40 km/h NB green-wave offsets cut total person-hours lost by **22.3%**. Adding **cycle-preserving, queue-guarded Bus Signal Priority** (denying priority whenever downstream occupancy `≥ 0.85` and repaying cycle debt inside the same 90s cycle) cut total person-hours by **33.2%**. Shifting 15% of peak car departures by ±15 min reached **−38.4%** person-hours and **−62.5%** car stops while keeping cross-street queues below baseline.
- **Negative Result #2 (`EXP-05` Physics Ceiling):** Increasing car demand by just **+25%** overwhelms even the best Green Wave + TSP controller (`524.3` person-hours lost — **+15.9% worse than the unsynced baseline**). Signal timing eliminates avoidable stop-and-go below capacity, not oversaturated volume.

## Quickstart & Reproduction

Requires Python 3.12+ and [`uv`](https://docs.astral.sh/uv/) (no `sudo`; `eclipse-sumo` installs as a PyPI wheel):

```bash
uv sync
uv run python scripts/fetch_real_data.py     # Download OSM XML & ARTESP GTFS (SHA-256 logged)
uv run python scripts/build_network.py       # Build net/pereira_barreto.net.xml + topology JSON
uv run python -m src.run_experiments         # Run EXP-00..05 across seeds 42, 43, 44 (18 runs)
uv run python scripts/export_web_data.py     # Refresh web/data.js
uv run pytest -q && uv run python scripts/verify_experiments.py
```

Open the interactive viewer locally (zero build step):
```bash
python3 -m http.server 8000
# Visit http://127.0.0.1:8000/web/
```

## Documentation

- [`RESEARCH_CHARTER.md`](RESEARCH_CHARTER.md) — Epistemic labeling rules (`Observed` vs `ASSUMPTION` vs `Demonstrated`) and acceptance criteria
- [`docs/SOURCES.md`](docs/SOURCES.md) — Verified primary URLs, SHA-256 hashes, OSM topology fixes, and ready-to-file PT-BR e-SIC/LAI request
- [`experiments/registry.md`](experiments/registry.md) — Full experiment ledger, parameters, negative results, and omissions
- [`docs/DISCUSSION_2_PITCH.md`](docs/DISCUSSION_2_PITCH.md) — Ready-to-post seed proposal for Tokens4Humanity Discussion #2
- [`CONTRIBUTING.md`](CONTRIBUTING.md) & [`AGENTS.md`](AGENTS.md) — Contributor workflow and automated verification rules

## License

Code and documentation are licensed under [Apache-2.0](LICENSE). See [NOTICE](NOTICE) for third-party open data attributions (OpenStreetMap ODbL, ARTESP GTFS, Prefeitura de Santo André PlanMob).
