# Research Charter

**Core Question:** *Can we eliminate — or meaningfully reduce — rush-hour traffic jams along an urban corridor without building a single new road, and can we prove whether a jam actually disappeared instead of moving onto neighboring streets?*

A simulation shows what is mechanically plausible under stated assumptions; **a working simulation is not proof of real-world field impact until calibrated against measured street counts and validated in the field.**

---

## Epistemic Labels (Label Every Claim)

Adapted directly from Tokens4Humanity's research protocol:

| Label | Minimum Supporting Record |
|---|---|
| **Observed** | Primary public source URL, exact dataset/document identifier, retrieval date, and SHA-256 hash where downloaded (e.g., OSM Overpass export, ARTESP GTFS, PlanMob Santo André PDF). |
| **Measured** | Direct empirical count or sensor series with units, timestamp, 15-minute intervals, mode classification, and weekday/vacation context (e.g., DET e-SIC radar/loop counts or anonymized field counts). |
| **Demonstrated (Simulated)** | Reproducible SUMO + TraCI run with exact git commit, `.net.xml`, random seeds (`≥ 3`), fixed controls, and zero unacknowledged teleports or collisions. |
| **Hypothesized** | Explicit mechanism, inputs, expected KPI shift, and a falsification condition. |
| **Disputed** | Conflicting data or parameter sensitivity where outcomes change sign across plausible assumptions. |
| **Falsified** | Reproducible configuration demonstrating where an intervention fails or moves congestion onto neighbors (e.g., `EXP-01` naive green steal, `EXP-05` oversaturation). |
| **Unknown** | Missing real-world input and the exact action that resolves it (currently: DET's 51 PlanMob count station spreadsheets and current COI signal timing tables). |

**Non-negotiable rule:** Any input not yet backed by measured local counts MUST be labeled **`ASSUMPTION (Pending DET e-SIC counts)`** in code, JSON outputs, docs, and the web UI.

---

## Acceptance Checks

- **Evidence (`EVD`):** Source URL, date, file SHA-256, units, and explicit limitations (including Santo André's RIT rev.18 rule excluding December/January/July school-vacation months from typical-weekday baselines).
- **Experiment (`EXP`):**
  1. Identical road network (`.net.xml`) and identical total trip count across all comparison runs (`EXP-00` through `EXP-04`).
  2. Multi-seed evaluation (`≥ 3` seeds) reporting `mean ± std`.
  3. Whole-grid metrics always logged: **person-hours lost** (`car × 1.3 + bus × 45 + pedestrian × 1.0`), car travel time & stops, bus commercial speed (km/h), **cross-street max queue & mean delay**, **pedestrian crossing wait**, and **SUMO teleports & collisions**.
  4. **Zero hidden teleports:** Valid comparison scenarios (`EXP-00..04`) must finish with `teleports == 0` and `collisions == 0`.
  5. **Report negative results prominently:** Never hide an experiment that failed, moved a jam onto cross-streets (`EXP-01`), or hit the capacity wall (`EXP-05`).
- **Privacy & Safety:** Never commit raw street video containing identifiable faces or license plates, never commit API keys or personal records, and never alter physical infrastructure. Field validation belongs strictly to municipal traffic engineers (Prefeitura de Santo André DET / COI).
