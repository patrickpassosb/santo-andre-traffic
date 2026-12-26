# Draft Reply for Tokens4Humanity Discussion #2 (Traffic)

*Ready to post at `https://github.com/orgs/Tokens4Humanity/discussions/2` (attach `docs/figures/web-desktop.png` directly in the GitHub comment box).*

---

Hey Igor and everyone — I'd love to help kick off the **Traffic** repository with a working first corridor in **Santo André, SP (Brazil)**: **Av. Pereira Barreto** (2.3–2.4 km from Rua Caminho do Pilar / Av. Ramiro Colleoni to Av. Lauro Gomes, 10 signalized intersections + a 2-block cross-street buffer).

### Why Santo André is a great seed city
Digging into Santo André's official [PlanMob Executive Summary](https://web.santoandre.sp.gov.br/imgeditor/file/SMU/PlanMob%20Santo%20Andre%CC%81%20-%20Suma%CC%81rio%20Executivo%20(pg%20dupla%20-%20%20internet).pdf), only **22%** of the city's traffic lights are connected to a central signal system (only **10%** real-time; 39% are split across 3 separate contractors). That means coordinated offline timing plans and targeted bus priority are directly actionable on existing controllers — no new roads or adaptive hardware required.

### Sources verified so far (observed vs. still missing)
- **Observed — Road & signal geometry:** OpenStreetMap Overpass export → Eclipse SUMO (`2,625` edges, `10` corridor signals, `13` clean cross-street routes, `10` signalized pedestrian crossing routes).
- **Observed — Metropolitan / Corredor ABD bus schedules:** [ARTESP Open Data GTFS](https://dadosabertos.artesp.sp.gov.br/dataset/92e8bb31-df66-4700-ad9a-42a48f04fb7f) (updated `2026-12-03`): **9 real routes**, **47 corridor stops**, **105** weekday `07:00–08:00` bus trips (`287, 285, 286, 366, 196, 287PIR, 151, 287UBUS, 027EX1`).
- **Observed — Speed benchmarks & radar sites:** PlanMob reports `18.30 km/h` average speed on Corredor ABD (`13.13–14.76 km/h` mixed buses) and references **51 classified count stations**; the city's [Sept 2026 radar registry](https://portais.santoandre.sp.gov.br/observatoriomob/wp-content/uploads/sites/14/2026/09/Portal-do-Transito-Equipamentos-de-Fiscalizacao-Eletronica.pdf) lists 5 fixed sensors directly on this segment.
- **Missing (`ASSUMPTION` for now, e-SIC filed):** Raw 15-min hourly counts from DET's 51 PlanMob stations and current COI signal timing tables are not published as CSVs yet. We are filing an official LAI / e-SIC request to Prefeitura de Santo André (DET), and labeling our baseline car (`1,940/h`) and pedestrian (`240/h`) volumes explicitly as `ASSUMPTION (Pending DET e-SIC counts)` until measured counts arrive. *(Note: Santo André's RIT rev.18 standard excludes Dec/Jan/Jul vacation months from typical-weekday field counts.)*

### First Reproducible Experiment (`EXP-00..05` · 3 seeds · 0 teleports · 0 collisions)
Built with `uv` + `eclipse-sumo` (`1.29.0.1` PyPI wheel) + Python TraCI. Fixed road network and identical `2,285` total trips across `EXP-00..04` (`person-hours lost = car×1.3 + bus×45 + ped×1.0`):

| Experiment | Person-Hours Lost | Bus Speed | Car Stops | Cross-Street Max Queue | Cross Delay | Ped Wait |
|---|---:|---:|---:|---:|---:|---:|
| **EXP-00** Baseline (Unsynced 90s) | `452.5 ± 11.8` (ref) | `18.8 km/h` | `10.92` | `22.3` (ref) | `27.4s` | `12.9s` |
| **EXP-01** Naive Green Steal (+15s Main / −15s Cross) *[Spillover Trap]* | `208.4 ± 3.0` (`-53.9%`) | `24.4 km/h` | `3.03` | **`32.3` (`+44.8%`)** | **`48.3s` (`+76.3%`)** | **`20.9s` (`+62.3%`)** |
| **EXP-02** Green Wave (40 km/h NB offset, fair splits) | `351.6 ± 16.0` (`-22.3%`) | `21.2 km/h` | `9.58` | `15.0` (`-32.8%`) | `28.3s` | `13.2s` |
| **EXP-03** Green Wave + Cycle-Preserving Queue-Guarded Bus TSP (`occ < 0.85`) | `302.4 ± 13.8` (`-33.2%`) | `21.7 km/h` | `6.00` | `17.7` (`-20.9%`) | `30.4s` | `14.8s` |
| **EXP-04** Staggered Peak (±15 min, 15% cars) + GW + TSP | **`278.6 ± 35.4` (`-38.4%`)** | **`21.9 km/h`** | **`4.11`** | `18.3` (`-17.9%`) | `30.6s` | `15.3s` |
| **EXP-05** Saturation Stress Test (1.25× Car Demand) *[Physics Ceiling]* | **`524.3 ± 19.2` (`+15.9%`)** | `18.5 km/h` | `14.59` | `21.0` | `33.5s` | `14.1s` |

### Key Honest Takeaways (Including What Failed)
1. **Stealing green moves the jam (`EXP-01`):** Giving main-avenue traffic +15s from cross-streets blew up side-street queues (`+44.8%`), cross-street delay (`+76.3%`), and pedestrian waits (`+62.3%`).
2. **Naive TSP broke the Green Wave:** Our first non-cycle-preserving TSP draft drifted intersection clocks out of sync and performed *worse* than Green Wave alone; switching to **cycle-preserving TSP with a `<0.85` downstream occupancy spillover guard** (blocking ~37/220 bus priority requests per hour) unlocked `-33.2%` person-hours without side-street spillover.
3. **Hard physics ceiling (`EXP-05`):** +25% extra car demand wipes out all signal-timing gains (`+15.9%` worse than unsynced baseline).

Happy to open a PR to seed a new `Tokens4Humanity/traffic` repo (Apache-2.0, full SUMO + pytest + static interactive HTML viewer ready), and invite others to plug in cities that already publish open loop-detector counts (e.g., São Paulo CET, Portland, Zurich, or DET Santo André once our e-SIC reply arrives)!
