# Experiment Registry

All experiments run headless **Eclipse SUMO `1.29.0.1`** via Python **TraCI** on the identical road network (`net/pereira_barreto.net.xml`, `2,625` edges, `10` corridor signals) over a 1-hour morning rush window (`07:00–08:00`, `3,600s` departures + `900s` clean drain) across **3 deterministic seeds (`42, 43, 44`)**.

Per-seed raw metrics live in [`results/runs.csv`](../results/runs.csv); aggregated means and standard deviations live in [`results/summary.json`](../results/summary.json).

---

## Summary Ledger (`Demonstrated (Simulated)` · 18 Runs Total)

| ID | Role | Total Trips (Car / Bus / Ped) | Signal & Demand Configuration | Person-Hours Lost (`mean ± std`) | Δ vs EXP-00 | Bus Speed (km/h) | Car Stops / Trip | Cross Max Queue (veh) | Cross Mean Delay (s) | Ped Mean Wait (s) | TSP Grants / Occ-Blocked | Teleports / Collisions |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **EXP-00** | Control | 2,285 (`1940 / 105 / 240`) | Normalized 90s fixed cycles, `offset=0s` (unsynced) | `452.49 ± 11.80` | `0.0%` | `18.75 ± 0.28` | `10.92` | `22.3` | `27.4` | `12.9` | `0 / 0` | `0 / 0` |
| **EXP-01** | **Negative Control (Spillover)** | 2,285 (`1940 / 105 / 240`) | Naive Green Steal: `+15s` main corridor / `−15s` cross-street, `offset=0s` | `208.41 ± 3.01` | `-53.9%` | `24.38 ± 0.15` | `3.03` | **`32.3` (`+44.8%`)** | **`48.3` (`+76.3%`)** | **`20.9` (`+62.3%`)** | `0 / 0` | `0 / 0` |
| **EXP-02** | Intervention | 2,285 (`1940 / 105 / 240`) | Fair 90s splits preserved; NB Green Wave offsets at `40 km/h` | `351.58 ± 16.03` | **`-22.3%`** | `21.16 ± 0.35` | `9.58` | `15.0` (`-32.8%`) | `28.3` | `13.2` (`+3.0%`) | `0 / 0` | `0 / 0` |
| **EXP-03** | Intervention | 2,285 (`1940 / 105 / 240`) | `EXP-02` + Cycle-Preserving Queue-Guarded Bus TSP (`dist<=140m`, `occ<0.85`, `max_ext=8s`, `min_cross>=14s`) | `302.43 ± 13.79` | **`-33.2%`** | `21.72 ± 0.39` | `6.00` | `17.7` (`-20.9%`) | `30.4` | `14.8` (`+14.8%`) | `182.7 / 37.0` | `0 / 0` |
| **EXP-04** | Intervention | 2,285 (`1940 / 105 / 240`) | `EXP-03` + Staggered Departures (`15%` of corridor cars shifted `±15 min` within same hour) | **`278.55 ± 35.35`** | **`-38.4%`** | **`21.94 ± 1.23`** | **`4.11`** | `18.3` (`-17.9%`) | `30.6` | `15.3` (`+19.3%`) | `180.3 / 37.3` | `0 / 0` |
| **EXP-05** | **Negative Control (Saturation)** | 2,770 (`2425 / 105 / 240`) | `EXP-03` (best GW + TSP controller) under `1.25×` car demand | **`524.32 ± 19.17`** | **`+15.9%`** | `18.49 ± 0.37` | `14.59` | `21.0` (`-6.0%`) | `33.5` | `14.1` (`+9.4%`) | `181.7 / 37.0` | `0 / 0` |

---

## Notable Failed / Intermediate Engineering Findings (Logged Honestly)

1. **Non-cycle-preserving TSP broke the Green Wave:** An earlier draft of `EXP-03` called `traci.trafficlight.setPhaseDuration(tid, rem_s + 10)` without repaying the extension inside the same 90s cycle. That drifted signal clocks out of sync and *worsened* person-hours relative to `EXP-02` (`342` vs `304` on seed 42). Switching to **cycle-preserving TSP** (repaying `+d` extension on the next cross phase, or repaying `-d` early green on the next main phase) locked the 90s cycle and delivered `-33.2%` person-hours lost.
2. **Spillover guard mattered (`37` blocked requests/hour):** In `EXP-03..05`, roughly **17%** of bus priority triggers were intentionally denied because downstream lane occupancy exceeded `0.85`, preventing buses from entering already-full blocks and locking upstream junctions.
3. **Seed variance in `EXP-04`:** Notice `EXP-04` has higher inter-seed standard deviation (`±35.35` person-hours) than `EXP-03` (`±13.79`) — on seed 42, shifting car platoons slightly reduced bus TSP triggers (`173` vs `189`), while seeds 43 and 44 dropped strongly (`240.5` and `284.7`). Running `≥ 3` seeds prevented cherry-picking a single lucky seed.
4. **Omissions for v0.2:**
   - Replace `ASSUMPTION` car/ped volumes with DET's official e-SIC counts once received.
   - Add SATrans municipal bus frequencies alongside ARTESP metropolitan GTFS.
   - Separate Corredor ABD median busway routing from mixed-traffic municipal buses once SB OSM median connectivity is audited.
   - Test evening peak (`17:00–19:00`, SB dominant direction) and bidirectional bandwidth optimization (`MAXBAND`).
