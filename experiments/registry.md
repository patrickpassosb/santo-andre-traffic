# Experiment Registry (`v0.2` — Corredor ABD Trolleybus Edition)

All experiments run headless **Eclipse SUMO `1.29.0.1`** via Python **TraCI** on the identical road network (`net/pereira_barreto.net.xml`, `2,625` edges, `10` corridor signals, `7` dedicated Corredor ABD median signal heads, `25` continuous pure Corredor ABD NB busway edges) over a 1-hour morning rush window (`07:00–08:00`, `3,600s` departures + `900s` clean drain) across **3 deterministic seeds (`42, 43, 44`)**.

Per-seed raw metrics live in [`results/runs.csv`](../results/runs.csv); aggregated means and standard deviations live in [`results/summary.json`](../results/summary.json).

---

## Summary Ledger (`Demonstrated (Simulated)` · 18 Runs Total · 0 Teleports · 0 Collisions)

Trip counts fixed identically across `EXP-00..04`: `2,285` total (`1,940` cars, `86` Corredor ABD articulated trolleybuses on ARTESP lines `285/286/287/287PIR/287UBUS`, `19` mixed-lane ARTESP buses on `366/196/151/027EX1`, `240` pedestrians).

| ID | Role | Total Trips | Signal & Demand Configuration | Person-Hours Lost (`mean ± std`) | Δ vs EXP-00 | ABD Trolleybus Speed (`All / NB Pure`) | ABD Stops / Trip (`NB`) | ABD Max Q (`Avg`) | Car Trip (s) & Stops | Cross Max Q (`Delay`) | Ped Wait (s) | TSP (`OK / Occ-Blk`) | Telep / Coll |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **EXP-00** | Control | 2,285 | Normalized 90s fixed cycles, `offset=0s` (unsynced); ABD protected concurrently | `502.40 ± 2.47` | `0.0%` | `21.6 / 22.5 km/h` | `5.58 (4.06)` | `5.0 (1.25)` | `353.7s / 4.60` | `27.0 (35.4s)` | `14.6` | `0 / 0` | `0 / 0` |
| **EXP-01** | **Negative Control (Car-Only Trap)** | 2,285 | `+15s` main cars / `−15s` cross-streets / starves dedicated ABD median to `16s` stage | **`749.41 ± 16.84`** | **`+49.2%`** | **`18.5 / 15.9 km/h`** (`-29.5%` NB) | **`7.02 (8.83)`** | **`7.0 (2.77)`** | `339.1s / 4.17` | **`55.3 (157.6s)`** | **`26.6`** | `0 / 0` | `0 / 0` |
| **EXP-02** | Intervention | 2,285 | Fair 90s splits preserved; NB Green Wave offsets (`40 km/h`) synced for cars + ABD | `382.63 ± 4.69` | **`-23.8%`** | `23.5 / 23.5 km/h` (`+8.7%`) | `3.74 (3.54)` | `4.0 (0.85)` | `342.4s / 4.23` | `18.0 (34.9s)` | `15.6` | `0 / 0` | `0 / 0` |
| **EXP-03** | Intervention | 2,285 | `EXP-02` + Master-Clock Cycle-Locked, Boarding-Aware, Queue-Guarded `ABD-TSP` (`160m` detect, `occ<0.85`, `max_ext=7.5s`, `min_cross>=12.5s`, `cooldown=120s`) | `357.82 ± 8.80` | **`-28.8%`** | `23.8 / 23.7 km/h` (`+10.0%`) | `3.72 (3.52)` | `4.3 (0.82)` | `339.2s / 4.27` | `18.7 (35.6s)` | `16.4` | `159.7 / 4.7` | `0 / 0` |
| **EXP-04** | Intervention | 2,285 | `EXP-03` + Staggered Departures (`15%` of corridor cars shifted `±15 min` within same hour) | **`350.20 ± 4.25`** | **`-30.3%`** | **`23.9 / 23.7 km/h`** (`+10.4%`) | **`3.64 (3.48)`** | `4.3 (0.84)` | **`331.7s / 4.08`** | `19.3 (36.1s)` | `16.7` | `154.3 / 6.0` | `0 / 0` |
| **EXP-05** | **Negative Control (Saturation + BRT Insulation)** | 2,770 | `EXP-03` (best GW + ABD-TSP controller) under `1.25×` car demand (`2,425` cars) | **`514.49 ± 10.55`** | **`+2.4%`** | `22.8 /` **`23.8 km/h`** *(NB insulated!)* | `4.50 (3.52)` | `4.0 (0.80)` | **`450.5s / 10.08`** | **`35.3 (58.1s)`** | `15.5` | `155.3 / 6.7` | `0 / 0` |

---

## Notable Failed / Intermediate Engineering Findings (Logged Honestly)

1. **Near-side boarding stop false TSP trigger (caught & fixed in v0.2):** Early v0.2 `EXP-03` triggered priority whenever a trolleybus was within 150 m of a stop line *without* checking `traci.vehicle.isStopped(vid)`. Trolleybuses parked 12 m before an intersection boarding passengers for 22s triggered early green/extension while their doors were open, wasted the green window, entered cooldown, and then hit a red light upon departure — making `EXP-03` *slower* than `EXP-02` (`22.1` vs `22.4 km/h`). Filtering out boarding vehicles (`not isStopped(vid)`) and triggering strictly on ETA need resolved this completely.
2. **Cumulative 1s/trigger cycle drift under naive debt bookkeeping (caught & fixed in v0.2):** Simply adding/subtracting `cycle_debt_s` in TraCI accumulated `~1.0s` of phase-boundary quantization drift per TSP trigger (`24–41s` drift over an hour at `S02` and `S07`), eventually breaking the Green Wave. Replacing debt counters with **exact master-clock resync** (anchoring each signal's natural Phase 0 mod `90.0s` on cycle 1 and forcing early/extended cycles back onto the exact master timestamp) locked cycle drift to `0.0s` across the entire hour.
3. **3-meter stub edge blinded TSP at `S08` (Rua Caminho do Pilar):** Inspecting per-signal TSP counts revealed `S08` fired `0` priority calls because its immediate incoming `Corredor ABD` edge (`720154502#2`) is only `2.9 m` long — a trolleybus crosses it in `<0.3s` between 1-second TraCI steps. Walking `160 m` upstream along the real spine (`abd_detect_lanes`) restored full detection across all 7 Corredor ABD intersections.
4. **Bottleneck metering illusion in `trolley_headway_cv` (`EXP-01`):** In `EXP-01`, starving the ABD signal to `16s` forced a 7-trolleybus queue that released exactly 1 articulated vehicle every `90.0s` (`CV = 0.00`), making naive arrival-gap CV look artificially uniform even during severe gridlock (`15.9 km/h`, `8.8` stops, `P95 = 834s`). We therefore report speed, stops/trip, P95 travel time, and ABD median halting queue alongside CV.
5. **v0.3 Roadmap (Pending Real Municipal Data):**
   - Replace `ASSUMPTION` car/ped volumes with Prefeitura de Santo André DET's 51 PlanMob count stations once e-SIC protocol **`12001820269`** (due `2027-01-26`) is answered.
   - Add SATrans municipal bus schedules alongside ARTESP metropolitan GTFS.
   - Audit and map southbound Corredor ABD median segments north of Rua Caminho do Pilar directly in OpenStreetMap so SB trolleybuses run on a 100% segregated median just like NB.
   - Add evening peak (`17:00–19:00`, SB dominant direction) and bidirectional bandwidth optimization (`MAXBAND`).
