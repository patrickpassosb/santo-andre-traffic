# Research Charter

**Core Question:** *Can we eliminate — or meaningfully reduce — rush-hour traffic jams along an urban corridor without building a single new road, and can we prove whether a jam actually disappeared instead of moving onto neighboring streets?*

A simulation shows what is mechanically plausible under stated assumptions; **a working simulation is not proof of real-world field impact until calibrated against measured street counts and validated in the field.**

---

## Epistemic Labels (Label Every Claim)

Adapted directly from Tokens4Humanity's research protocol:

| Label | Minimum Supporting Record |
|---|---|
| **Observed** | Primary public source URL, exact dataset/document identifier, retrieval date, and SHA-256 hash where downloaded (e.g., OSM Overpass export, strictly filtered ARTESP GTFS, PlanMob Santo André PDF). |
| **Measured** | Direct empirical count or sensor series with units, timestamp, 15-minute intervals, mode classification, and weekday/vacation context (e.g., DET e-SIC radar/loop counts or anonymized field counts). |
| **Demonstrated (Uncalibrated Simulation)** | Reproducible SUMO + TraCI run with exact git commit, `.net.xml`, `≥ 20` committed seeds with paired 95% Student-t CIs, fixed matched controls, `--collision.check-junctions true`, `0` teleports & `0` collisions across all 140 committed normal runs (`EXP-00..06`, seeds `42..61`), and full disclosure of out-of-sample holdout testing (`seeds 62..81`: `138/140` clean, `~1.4%` residual rate) and stress-run collision types. |
| **Hypothesized** | Explicit mechanism, inputs, expected KPI shift, and a falsification condition. |
| **Disputed** | Conflicting data or parameter sensitivity where outcomes change sign across plausible assumptions. |
| **Falsified / Null** | Reproducible configuration demonstrating where an intervention worsens side streets & pedestrians (`EXP-01`), delivers no speed benefit to segregated NB Corredor ABD buses (`EXP-04` vs `EXP-02`), or hits a demand ceiling (`EXP-07`/`EXP-08`). |
| **Unknown** | Missing real-world input and the exact action that resolves it (currently: DET's 51 PlanMob count stations, enforcement sensor series, and live signal timing sheets — requested under Santo André e-SIC protocol `12001820269`, due `2027-01-26`). |

**Non-negotiable rule:** Any input not yet backed by measured local counts MUST be labeled **`UNCALIBRATED ASSUMPTION (Pending DET e-SIC protocol 12001820269)`** in code, JSON outputs, docs, and the web UI.

---

## Acceptance Checks

- **Evidence (`EVD`):** Source URL, date, file SHA-256, units, and explicit limitations (including Santo André's RIT rev.18 rule excluding December/January/July school-vacation months from typical-weekday baselines, and OSM's one-way NB mapping of the central Corredor ABD busway north of `S08`).
- **Experiment (`EXP`):**
  1. Identical road network (`.net.xml`) and identical measured trip counts (`2,273`) across all normal comparison runs (`EXP-00` through `EXP-06`), and identical paired `1.25×` demand (`2,758`) across saturation controls (`EXP-07` and `EXP-08`).
  2. Multi-seed evaluation (`20` committed seeds `42..61` = `180` runs) using Common Random Numbers on all demand inputs (identical bus dwells, pedestrian departures, and individual vehicle route/turn assignments per seed; SUMO's internal driver-imperfection streams still diverge across scenarios), reporting both unweighted means ± 95% CIs and **paired per-seed deltas ± 95% CIs**.
  3. Whole-grid, direction-separated metrics always logged: **unweighted vehicle-hours lost** by mode and direction, **person-hours lost across 3 directional occupancy sensitivity tiers** (`car × 1.3`, `mixed bus × 35`, `ped × 1.0`, Corredor ABD NB/SB: `low 40/25`, `mid 70/40`, `high 110/60`), car travel time & stops (NB vs SB), Corredor ABD speed (NB pure busway vs SB mixed-lane caveat), **cross-street max queue & mean delay**, **TraCI-verified pure-signalized pedestrian waiting time across all 8 pedestrian-signalized intersections** (0 unsignalized crossings), and **SUMO teleports, junction-checked collisions, and unfinished trips**.
  4. **Strict per-run safety gate (`EXP-00..06`, 140 committed runs) + out-of-sample holdout & stress disclosure:** Every committed run of `EXP-00..06` (seeds `42..61`, `140/140` runs) must finish with `teleports == 0`, `collisions == 0` (with `--collision.check-junctions true`), and `unfinished_measured == 0`. Across `140` fresh out-of-sample holdout runs (`seeds 62..81`, `EXP-00..06`), `138/140` were clean (`EXP-02 s67`: `5 cm` low-speed mid-block Krauss nudge; `EXP-00 s81`: `1` same-lane diverge overlap inside joined junction `S03` during green, not a signal conflict — expect a residual rate of `~1–1.5%` of runs). Every run of `EXP-07..08` (`40/40`) must finish with `unfinished_measured == 0`, with stress collisions disclosed by type (`1` spillback car-pedestrian hit at `S08` `:6814331741` in `EXP-07 s42` and `3` stopped side-swipes at `S06` in `EXP-07 s51/s52` and `EXP-08 s56`).
  5. **Report negative, isolated, and null results prominently:** Never hide side-street/pedestrian spillover (`EXP-01`), zero segregated NB bus speed gain from TSP (`EXP-04` vs `EXP-02`), isolated partial stagger (`EXP-05`) vs combined (`EXP-06`), or the capacity ceiling (`EXP-07` vs `EXP-08`).
- **Privacy & Safety:** Never commit raw street video containing identifiable faces or license plates, never commit API keys or personal records, never claim simulation telemetry certifies physical traffic safety, and never alter physical infrastructure. Field validation belongs strictly to municipal traffic engineers (Prefeitura de Santo André DET / COI).
