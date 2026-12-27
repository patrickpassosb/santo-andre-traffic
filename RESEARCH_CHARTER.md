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
| **Demonstrated (Uncalibrated Simulation)** | Reproducible SUMO + TraCI run with exact git commit, `.net.xml`, `≥ 10` deterministic seeds with paired 95% Student-t CIs, fixed matched controls, `--collision.check-junctions true`, `0` teleports & `0` collisions on committed normal runs (`EXP-00..06`, seeds `42..51`), and full disclosure of any rare fresh-seed artifacts. |
| **Hypothesized** | Explicit mechanism, inputs, expected KPI shift, and a falsification condition. |
| **Disputed** | Conflicting data or parameter sensitivity where outcomes change sign across plausible assumptions. |
| **Falsified / Null** | Reproducible configuration demonstrating where an intervention fails, shifts jams onto neighbors (`EXP-01`), delivers no transit speed benefit (`EXP-04` ABD-TSP vs `EXP-02`), or hits a demand ceiling (`EXP-07`/`EXP-08`). |
| **Unknown** | Missing real-world input and the exact action that resolves it (currently: DET's 51 PlanMob count stations, enforcement sensor series, and live signal timing sheets — requested under Santo André e-SIC protocol `12001820269`, due `2027-01-26`). |

**Non-negotiable rule:** Any input not yet backed by measured local counts MUST be labeled **`UNCALIBRATED ASSUMPTION (Pending DET e-SIC protocol 12001820269)`** in code, JSON outputs, docs, and the web UI.

---

## Acceptance Checks

- **Evidence (`EVD`):** Source URL, date, file SHA-256, units, and explicit limitations (including Santo André's RIT rev.18 rule excluding December/January/July school-vacation months from typical-weekday baselines, and OSM's one-way NB mapping of the central Corredor ABD busway north of `S08`).
- **Experiment (`EXP`):**
  1. Identical road network (`.net.xml`) and identical measured trip counts (`2,273`) across all normal comparison runs (`EXP-00` through `EXP-06`), and identical paired `1.25×` demand (`2,758`) across saturation controls (`EXP-07` and `EXP-08`).
  2. Multi-seed evaluation (`10` seeds `42..51` = `90` runs) using Common Random Numbers (CRN) and reporting both unweighted means ± 95% CIs and **paired per-seed deltas ± 95% CIs**.
  3. Whole-grid, direction-separated metrics always logged: **unweighted vehicle-hours lost** by mode and direction, **person-hours lost across 3 directional occupancy sensitivity tiers** (`car × 1.3`, `mixed bus × 35`, `ped × 1.0`, Corredor ABD NB/SB: `low 40/25`, `mid 70/40`, `high 110/60`), car travel time & stops (NB vs SB), Corredor ABD speed (NB pure busway vs SB mixed-lane caveat), **cross-street max queue & mean delay**, **approximate corridor pedestrian waiting time**, and **SUMO teleports, junction-checked collisions, and unfinished trips**.
  4. **Strict per-run safety gate on committed seeds (`EXP-00..06`) + honest fresh-seed disclosure:** Every committed run of `EXP-00..06` (seeds `42..51`, `70/70` runs) must finish with `teleports == 0`, `collisions == 0` (with `--collision.check-junctions true`), and `unfinished_measured == 0`; any rare joined-junction collision observed on fresh out-of-sample seeds (e.g., `1/70` in `EXP-01 seed 58` at `S03`) must be disclosed transparently rather than claiming universal zero crashes. Every run of `EXP-07..08` (`20/20`) must finish with `unfinished_measured == 0`, with any saturation teleport/collision disclosed transparently.
  5. **Report negative, isolated, and null results prominently:** Never hide an intervention that moved jams onto side streets (`EXP-01`), delivered no transit speed benefit (`EXP-04` vs `EXP-02`), isolate combined interventions (`EXP-05` stagger alone vs `EXP-06` combined), and show the capacity ceiling (`EXP-07` vs `EXP-08`).
- **Privacy & Safety:** Never commit raw street video containing identifiable faces or license plates, never commit API keys or personal records, never claim simulation telemetry certifies physical traffic safety, and never alter physical infrastructure. Field validation belongs strictly to municipal traffic engineers (Prefeitura de Santo André DET / COI).
