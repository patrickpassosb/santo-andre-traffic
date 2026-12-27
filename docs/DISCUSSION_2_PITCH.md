# Tokens4Humanity Discussion #2 — Updated v0.4 Status Note

*Note: An initial seed comment was posted on [Tokens4Humanity Discussion #2](https://github.com/orgs/Tokens4Humanity/discussions/2#discussioncomment-20773717) on `2026-12-26`. Following two independent read-only adversarial reviews (Claude Opus 5.5) that caught serious flaws in v0.1/v0.2 (reversed SUMO offset sign, junction foe conflicts, missing pedestrian clearance, off-avenue GTFS routes, and misattributed stagger gains), the text below reflects the audited **`v0.4`** methodology demo and exact 10-seed results — ready to post as a follow-up update if desired.*

---

Update on our **Santo André, SP (Av. Pereira Barreto & Corredor ABD)** open-science SUMO corridor seed (`https://github.com/patrickpassosb/santo-andre-traffic`, Apache-2.0):

After running two independent read-only adversarial audits (Claude Opus 5.5), we rebuilt the pipeline to **`v0.4`** to eliminate every modeling bug and overclaim we found — including a reversed SUMO offset sign in v0.1/v0.2, junction foe conflicts, missing CONTRAN Vol. V pedestrian clearance, off-avenue GTFS routes, and a confounded stagger attribution.

### What is Observed vs. Uncalibrated Assumption
- **Observed — Road & signal geometry:** OpenStreetMap Overpass export → Eclipse SUMO (`2,625` edges, `9` active corridor signals `S01..S09` + uncontrolled 2-link end node `S10`, `25` continuous pure NB `Corredor ABD` busway edges). *Mapping gap disclosed:* OSM maps the central ABD median one-way NB north of `S08`, so SB trunk buses run in mixed car lanes in this simulation (real Corredor ABD has an SB busway too).
- **Observed — Strictly filtered ARTESP GTFS (`2026-12-03`):** **6 routes** stopping directly on Av. Pereira Barreto / Corredor ABD (`285, 286, 287, 287PIR, 287UBUS` trunk + `196` mixed = **93** weekday `07:00–08:00` departures, **21** stops), with GPS-snapped real stations (**Parada Metropolitana Pilar, Estela, Gilda, Paraíso**).
- **Observed — Infrastructure context:** PlanMob Santo André reports only **22%** of signals centralized (**10%** real-time), `18.30 km/h` average speed on Corredor ABD, and **51** count stations; Sept 2026 radar registry lists 5 sensors on this corridor.
- **UNCALIBRATED ASSUMPTION (e-SIC filed):** Car (`1,940/h`, incl. `1/6 ≈ 16.7%` taking direct off-avenue turns across 5 junctions and `760/h` cross-street cars across 7 signalized junctions), pedestrian (`240/h`, `30/h` at each of all **8** pedestrian-signalized intersections including mid-block `S04`), live signal timings, propulsion mix, and directional occupancy weights. Official Santo André LAI/e-SIC request **`#12001820269`** was filed `2026-12-26` (deadline **`2027-01-26`**) for DET's 51 PlanMob count stations, enforcement sensor series, and live signal timing sheets.

### Audited `v0.4` Results (`EXP-00..08` · 10 Committed Seeds `42..51` · 90 Runs · `--collision.check-junctions true`)
- Every 120s plan has **0 static foe conflicts**, **100% link coverage**, **CONTRAN Vol. V** pedestrian walk (`>= 6s`) + Flashing Don't Walk clearance (`ceil(L / 1.1 m/s)`), and a via-length all-red heuristic (`max(3s, ceil(via_len / 11 m/s) - 3s)`).
- **`0/70` teleports and `0/70` collisions across all 70 committed normal runs (`EXP-00..06`, seeds `42..51`)** and `0` unfinished trips in `90/90` runs. **Fresh-seed disclosure:** an independent 70-run audit on fresh seeds (`52..61`, `EXP-00..06`) saw `1/70` joined-junction collision + `1` teleport (`EXP-01 s58` at `S03`, ~1.4% of runs), confirming the core results hold across 20 seeds while rare joined-junction box-stalls can still occur.
- Common Random Numbers across runs; unweighted vehicle-hours led alongside 3 directional occupancy sensitivity tiers (`low 40/25`, `mid 70/40`, `high 110/60` pax NB/SB) and paired 95% Student-t CIs. Pedestrian wait is approximate (2 of 4 `S09` routes walk on sidewalks without crossing a signalized crosswalk; 6 routes at `S03/S05/S08` include nearby unsignalized waits).
- **Methodology demo caveat:** All deltas are measured against a **hypothetical unsynced reference (`offset = 0s`)**, not live city timings.

| Experiment | Trips | Unweighted Veh-Hr (`mean ± 95% CI`) | Paired Δ Veh-Hr (`vs ref`) | Person-Hr (`Low / Mid / High`) | ABD Speed (`NB Pure / SB Mixed*`) | Car Trip (`NB / SB`) | Cross Max Q (`veh`) | Ped Wait (`s`) | `Tele / Coll` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **EXP-00** Hypothetical Unsynced Ref (`offset=0s`) | 2,273 | `109.3 ± 5.7` | `0.0` | `368 / 501 / 678` | `20.5 / 14.1` | `522s / 387s` | `27.9` | `58.6s` | `0.0 / 0.0` |
| **EXP-01** Realistic Car-Favor Split (`+15s` main, ABD concurrent) | 2,273 | `97.9 ± 6.3` | `-11.4 ± 3.7` (`-10.4%`) | `324 / 440 / 596` (`-12.1%`) | `20.8 / 15.7` | `487s / 357s` | **`30.9` (`+10.8%`)** | **`62.1s` (`+6.0%`)** | `0.0 / 0.0` |
| **EXP-02** Sign-Fixed 40 km/h NB Green Wave | 2,273 | `73.3 ± 5.5` | **`-36.0 ± 3.5` (`-32.9%`)** | `281 / 392 / 540` (`-21.8%`) | `20.2 / 17.4` | `389s / 311s` | `23.7` (`-15.1%`) | `55.4s` (`-5.4%`) | `0.0 / 0.0` |
| **EXP-03** Bidirectional Balanced Wave (`38 km/h`) | 2,273 | `87.8 ± 4.1` | `-21.5 ± 4.1` (`-19.6%`) | `322 / 446 / 611` (`-11.0%`) | `20.1 / 15.7` | `486s / 289s` | `23.6` (`-15.4%`) | `55.1s` (`-6.0%`) | `0.0 / 0.0` |
| **EXP-04** NB Wave + CONTRAN-Safe `ABD-TSP` | 2,273 | `67.6 ± 5.4` | `-41.7 ± 3.7` (`-38.2%`) | `277 / 392 / 545` (`-21.8%`) | `20.0 / 17.1` | `357s / 308s` | `24.6` (`-11.8%`) | `56.4s` (`-3.8%`) | `0.0 / 0.0` |
| **EXP-05** Peak-Out Stagger Alone (`15%` corridor cars ≈ `23%` core-peak) | 2,273 | `82.7 ± 0.8` | `-26.6 ± 5.2` (`-24.3%`) | `285 / 394 / 539` (`-21.4%`) | `20.5 / 17.1` | `409s / 357s` | `27.8` (`-0.4%`) | `58.2s` (`-0.7%`) | `0.0 / 0.0` |
| **EXP-06** Combined Peak-Out Stagger + NB Wave + TSP | 2,273 | **`48.6 ± 0.8`** | **`-60.7 ± 5.5` (`-55.5%`)** | **`216 / 313 / 442` (`-37.5%`)** | `20.1 / 20.2` | **`286s / 276s`** | `24.9` (`-10.8%`) | `56.9s` (`-3.0%`) | `0.0 / 0.0` |
| **EXP-07** Saturation Stress Control (`1.25×` Unsynced) | 2,758 | `241.9 ± 8.1` | `0.0` (ref) | `632 / 809 / 1045` | `20.5 / 10.5` | `846s / 521s` | `39.1` | `56.5s` | `0.1 / 0.1` |
| **EXP-08** Saturation Stress Intervention (`1.25×` Wave + TSP) | 2,758 | `188.9 ± 6.6` | `-53.0 ± 5.5` (`-21.9%` vs `EXP-07`) | `510 / 661 / 862` (`-18.4%`) | `20.1 / 12.7` | `680s / 439s` | `37.0` (`-5.4%`) | `56.4s` (`-0.1%`) | `0.1 / 0.0` |

### Key Honest Takeaways (Including Negative & Null Results)
1. **Coordination beats green-stealing (`EXP-02` vs `EXP-01`):** Stealing `+15s` from side streets only cuts `-10.4%` vehicle-hours while worsening cross-street queues (`+10.8%`) and pedestrian waits (`+6.0%`). Fair coordination cuts `-32.9%` vehicle-hours and lowers side-street queues (`-15.1%`).
2. **Coordination beats even upper-bound within-hour staggering, and the two are complementary (`EXP-02` vs `EXP-05` vs `EXP-06`):** `EXP-05` removes the corridor's 30-min peak completely within the hour (making `-24.3%` an upper bound; achievability not modeled), yet isolated coordination (`-32.9%` veh-h) still beats it (`-9.4 ± 5.1h` paired; `-10.4 ± 3.9h` pooled over 20 seeds; cross queues `-14.7%`). Combining both is sub-additive yet strongly complementary: adding stagger on top of Wave + TSP cuts another `-18.9 ± 5.1h` (`-28.0%`) to reach `-55.5%` overall.
3. **TSP gives Corredor ABD no bus-speed benefit and an inconclusive person-hour effect (`EXP-04` vs `EXP-02`):** Paired `EXP-04` vs `EXP-02` gives `-0.13 ± 0.04 km/h` NB ABD speed and a small, inconclusive person-hour delta (`-0.1 ± 16.7h` on seeds 42–51; `-10.3 ± 10.6h` pooled over 20 seeds) — acting as a bus-triggered main-street green extension whose consistent benefit goes to NB cars (`-32s`) while slightly nudging cross queues (`+0.9` veh) and ped waits (`+0.9s`).
4. **Hard volume ceiling (`EXP-07` vs `EXP-08`):** Under `+25%` car demand, Wave + TSP cushions delay by `-21.9%` vs. matched unsynced control, yet total delay remains `+73%` worse than `EXP-00`.

Live static viewer: `https://patrickpassosb.github.io/santo-andre-traffic/web/?lang=en` (EN) / `?lang=pt` (PT-BR).
