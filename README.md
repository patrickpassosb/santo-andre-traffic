# Santo André Traffic Lab — Av. Pereira Barreto & Corredor ABD (`v0.2`)

**Can synchronized signals speed up Corredor ABD trolleybuses and cut rush-hour traffic jams without building a single new road — or shifting jams onto side streets?**

Open, reproducible Eclipse SUMO microscopic traffic simulation built as a seed project for [Tokens4Humanity Discussion #2 (Traffic)](https://github.com/orgs/Tokens4Humanity/discussions/2), upgraded in **`v0.2` (Corredor ABD Trolleybus Edition)** to explicitly model articulated overhead-wire trolleybuses on the dedicated median busway and verify that signal optimization **never hurts trolleybus efficiency**.

- **Interactive Viewer (Live):** [English (`EN`)](https://patrickpassosb.github.io/santo-andre-traffic/web/?lang=en) · [Português (`PT-BR`)](https://patrickpassosb.github.io/santo-andre-traffic/web/?lang=pt)

![Santo André Traffic Lab interactive viewer (v0.2 Corredor ABD Trolleybus Edition)](docs/figures/web-desktop.png)

## Why Santo André (Av. Pereira Barreto & Corredor ABD)?

According to Santo André's official [PlanMob Executive Summary](https://web.santoandre.sp.gov.br/imgeditor/file/SMU/PlanMob%20Santo%20Andre%CC%81%20-%20Suma%CC%81rio%20Executivo%20(pg%20dupla%20-%20%20internet).pdf), only **22%** of the municipality's traffic signals connect to a central signal system (*central semafórica*) and only **10%** adjust in real time (39% are split across three separate contractors). Meanwhile, **Corredor ABD** runs right down the center median of Av. Pereira Barreto carrying hundreds of thousands of daily metropolitan commuters on articulated electric trolleybuses — meaning any car-only signal tweak that starves the median busway degrades high-capacity public transit.

We model a **2.4 km** stretch of **Av. Pereira Barreto & Corredor ABD** (Av. Ramiro Colleoni / Praça Ives Ota south to Av. Lauro Gomes, **10 signalized intersections**, **7 dedicated Corredor ABD median signal heads**, + a **2-block cross-street buffer**) using:
- **Observed:** Real OpenStreetMap road geometry & signal nodes (`2,625` SUMO edges, including **25 continuous pure `Corredor ABD` busway edges** northbound), real **ARTESP GTFS** weekday `07:00–08:00` bus schedules (`9` metropolitan routes, `105` scheduled departures: **86 Corredor ABD trunk trolleybuses** on lines `285, 286, 287, 287PIR, 287UBUS` + **19 mixed-traffic buses** on `366, 196, 151, 027EX1`, updated `2026-12-03`), and official PlanMob speed benchmarks (`18.30 km/h` Corredor ABD).
- **ASSUMPTION (Pending DET e-SIC Protocol `12001820269`):** Car (`1,940/h`), pedestrian (`240/h`) volumes, and articulated trolleybus conservative peak occupancy (`110 pax`, rated `110–154 pax`) are explicitly labeled assumptions pending Prefeitura de Santo André's LAI response from its 51 PlanMob count stations (filed `2026-12-26`, due **`2027-01-26`**; see [`docs/SOURCES.md`](docs/SOURCES.md)).

## Main Findings (`v0.2` · 3 Seeds: 42, 43, 44 · 0 Teleports · 0 Collisions across all 18 runs)

Exact same road network and identical total trip count (`2,285` trips/h: `1,940` cars, `86` Corredor ABD trolleybuses, `19` mixed buses, `240` pedestrians) across `EXP-00` through `EXP-04`. Only `EXP-05` raises car demand by `+25%` (`2,770` trips) as a saturation stress test.

| Experiment | Trips | Person-Hours Lost (`car×1.3 + bus×45 + trolley×110 + ped×1`) | ABD Trolleybus Speed (`All / NB Pure`) | ABD Stops / Trip | ABD Max Queue (`Avg`) | Main Car Trip (s) | Cross Max Queue (veh) | Ped Wait (s) | TSP (`Grant / Blocked <0.85`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **EXP-00** Baseline (Unsynced 90s) | 2,285 | `502.4 ± 2.5` (ref) | `21.6 / 22.5 km/h` | `5.58` | `5.0 (1.25)` | `353.7` | `27.0` (ref) | `14.6` | `0 / 0` |
| **EXP-01** Naive Car-Only Steal (+15s Cars / −15s Cross / Starves ABD) *[Negative Control]* | 2,285 | **`749.4 ± 16.8` (`+49.2%`)** | **`18.5 / 15.9 km/h` (`-29.5%` NB)** | **`7.02` (`+25.8%`)** | **`7.0 (2.77)`** | `339.1` | **`55.3` (`+104.9%`)** | **`26.6` (`+81.7%`)** | `0 / 0` |
| **EXP-02** ABD-Safe Coordinated Green Wave (40 km/h NB, fair splits) | 2,285 | `382.6 ± 4.7` (`-23.8%`) | `23.5 / 23.5 km/h` (`+8.7%`) | `3.74` (`-33.0%`) | `4.0 (0.85)` | `342.4` | `18.0` (`-33.3%`) | `15.6` | `0 / 0` |
| **EXP-03** Green Wave + Master-Clock Queue-Guarded Trolleybus Priority (`ABD-TSP`) | 2,285 | `357.8 ± 8.8` (`-28.8%`) | `23.8 / 23.7 km/h` (`+10.0%`) | `3.72` (`-33.3%`) | `4.3 (0.82)` | `339.2` | `18.7` (`-30.9%`) | `16.4` | `160 / 5` |
| **EXP-04** Staggered Peak (±15 min, 15% cars) + GW + ABD-TSP | 2,285 | **`350.2 ± 4.3` (`-30.3%`)** | **`23.9 / 23.7 km/h` (`+10.4%`)** | **`3.64` (`-34.8%`)** | `4.3 (0.84)` | **`331.7`** | `19.3` (`-28.4%`) | `16.7` | `154 / 6` |
| **EXP-05** Saturation Stress Test (1.25× Car Demand, GW + ABD-TSP) *[Physics Ceiling + BRT Insulation]* | 2,770 | **`514.5 ± 10.6` (`+2.4%`)** | `22.8 /` **`23.8 km/h`** *(NB insulated!)* | `4.50` (`3.52` NB) | `4.0 (0.80)` | **`450.5`** (`10.1` st) | **`35.3` (`+30.9%`)** | `15.5` | `155 / 7` |

### What Worked — and What Failed
- **Negative Result #1 (`EXP-01` Car-Only Trap):** Optimizing solo cars by stealing +15s from cross-streets and starving dedicated Corredor ABD signals cuts NB trolleybus speed by **−29.5%** (`22.5 → 15.9 km/h`), doubles NB trolleybus stops (`4.06 → 8.83`), piles up **7.0 halted trolleybuses** on the median (avg `2.77`, 2.2× worse), spikes cross-street queues by **+104.9%**, and makes total person-hours **+49.2% WORSE**.
- **What Actually Worked (`EXP-02` → `EXP-04`):** Keeping fair cross-street splits while coordinating all 10 signals (including all 7 dedicated Corredor ABD signal heads) at 40 km/h NB cut total person-hours by **−23.8%** and boosted trolleybus speed **+8.7%**. Adding **master-clock cycle-locked, boarding-aware, queue-guarded `ABD-TSP`** (ignoring trolleybuses parked at boarding stops, denying priority whenever downstream block occupancy `≥ 0.85`, and resyncing strictly to the 90.0s Green Wave master clock) lifted trolleybus speed to **23.8 km/h (+10.0%)**, cut trolleybus delay **−32.9%**, cut total person-hours **−28.8%**, and kept cross-street queues **−30.9%** below baseline. Staggering 15% of peak car departures by ±15 min reached **−30.3%** person-hours and **−34.8%** trolleybus stops.
- **Negative Result #2 + BRT Insulation Proof (`EXP-05`):** Raising car demand by **+25%** breaks car lanes (`+66.5%` car delay, `10.1` stops/trip) and pushes total person-hours above the unsynced baseline (`514.5 h`). **Yet the segregated northbound Corredor ABD trolleybus lane stays completely insulated at `23.8 km/h`** (identical to `EXP-03`), while mixed-traffic buses drop to `19.8 km/h`.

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

Open the bilingual interactive viewer locally (zero build step):
```bash
python3 -m http.server 8000
# Visit http://127.0.0.1:8000/web/?lang=pt  (or ?lang=en)
```

## Documentation

- [`RESEARCH_CHARTER.md`](RESEARCH_CHARTER.md) — Epistemic labeling rules (`Observed` vs `ASSUMPTION` vs `Demonstrated`) and acceptance criteria
- [`docs/SOURCES.md`](docs/SOURCES.md) — Verified primary URLs, SHA-256 hashes, OSM/Corredor ABD topology notes, and filed PT-BR e-SIC/LAI protocol (`12001820269`)
- [`experiments/registry.md`](experiments/registry.md) — Full experiment ledger, v0.2 engineering findings (including failed TSP drafts), and v0.3 roadmap
- [`docs/DISCUSSION_2_PITCH.md`](docs/DISCUSSION_2_PITCH.md) — Seed proposal posted on Tokens4Humanity Discussion #2
- [`CONTRIBUTING.md`](CONTRIBUTING.md) & [`AGENTS.md`](AGENTS.md) — Contributor workflow and automated verification rules

## License

Code and documentation are licensed under [Apache-2.0](LICENSE). See [NOTICE](NOTICE) for third-party open data attributions (OpenStreetMap ODbL, ARTESP GTFS, Prefeitura de Santo André PlanMob).
