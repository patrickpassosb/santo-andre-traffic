# Tokens4Humanity Discussion #2 (Traffic) — Plain-English v0.5 Post

**Target thread:** https://github.com/orgs/Tokens4Humanity/discussions/2

---

I built an open, reproducible Eclipse SUMO simulation for **Santo André, SP, Brazil**: a real **2.4 km corridor** of **Av. Pereira Barreto and Corredor ABD** (Av. Ramiro Colleoni to Av. Lauro Gomes, 9 active signalized intersections plus a 2-block cross-street buffer).

- **Repository (Apache-2.0):** https://github.com/patrickpassosb/santo-andre-traffic
- **Interactive viewer (EN / PT-BR):** https://patrickpassosb.github.io/santo-andre-traffic/web/?lang=en

![Santo André Traffic Lab — Av. Pereira Barreto](https://raw.githubusercontent.com/patrickpassosb/santo-andre-traffic/main/docs/figures/web-desktop.png)

*(Update note: after three rounds of independent read-only adversarial reviews, I rebuilt the initial v0.1 draft into **v0.5**, fixing an early green-wave offset sign bug, junction foe conflicts, CONTRAN pedestrian clearance, ITE all-red timing, off-corridor GTFS routes, and 20-seed testing across 180 runs.)*

### What is observed vs. still assumed

- **Observed:** OpenStreetMap road geometry (`2,625` edges, `25` continuous northbound Corredor ABD busway edges) and strictly filtered **ARTESP GTFS** weekday `07:00–08:00` bus schedules (`6` routes stopping directly on the corridor, `93` departures/h, real stations Pilar, Estela, Gilda, and Paraíso). According to Santo André's PlanMob report, only **22%** of city traffic lights connect to a central system (**10%** real-time).
- **Assumed (pending city data):** Car (`1,940/h`) and pedestrian (`240/h` across all 8 pedestrian-signalized intersections) counts, plus current signal plans. I filed official public-records request **LAI / e-SIC `#12001820269`** on `2026-12-26` (due `2027-01-26`) for Santo André's 51 PlanMob count stations and live signal timing sheets. Until those arrive, this is a **methodology demo** measured against a hypothetical unsynced baseline (`150s` cycle, `0s` offset) — not field-ready signal prescriptions.
- **Mapping caveat:** OpenStreetMap maps the central Corredor ABD median one-way northbound north of `S08`, so southbound trunk buses share car lanes here (the real corridor has a segregated southbound busway).

### What the 20-seed experiments show (`v0.5` · 180 runs · identical `2,273` trips across `EXP-00..06`)

| Scenario | Vehicle-Hours Lost | Person-Hours (Mid Occ) | NB Corredor ABD Speed | Side-Street Max Queue | Ped Wait (`8` sigs) |
|---|---:|---:|---:|---:|---:|
| **EXP-00** Unsynced reference (`150s`) | `131.5 h` | `564 h` | `19.5 km/h` | `37.0 veh` | `64.6 s` |
| **EXP-01** Steal `+15s` from side streets | `95.1 h` (`-27.7%`) | `424 h` (`-24.7%`) | `20.8 km/h` | **`39.6` (`+7.0%`)** | **`69.5 s` (`+7.5%`)** |
| **EXP-02** NB Green Wave (`40 km/h`, fair splits) | `99.2 h` (`-24.6%`) | **`413 h` (`-26.7%`)** | **`20.9 km/h` (`+7.4%`)** | **`34.5` (`-6.6%`)** | `65.3 s` (`+1.1%`, flat) |
| **EXP-04** NB Wave + queue-guarded bus TSP | `91.7 h` (`-30.2%`) | `391 h` (`-30.7%`) | `20.8 km/h` *(no gain vs EXP-02)* | `35.0` (`-5.5%`) | `67.8 s` (`+4.9%`) |
| **EXP-05** Partial stagger alone (`~10%` cars ±15m) | `102.8 h` (`-21.8%`) | `500 h` (`-11.3%`) | `19.5 km/h` | `37.1` (`+0.3%`) | `64.2 s` (`-0.7%`) |
| **EXP-06** Combined Wave + TSP + partial stagger | **`63.7 h` (`-51.6%`)** | **`341 h` (`-39.5%`)** | **`20.9 km/h` (`+7.4%`)** | `34.9` (`-5.7%`) | `68.0 s` (`+5.1%`) |
| **EXP-07 / 08** `+25%` car demand (Unsynced → Wave+TSP) | `262.6 → 211.1 h` (`-19.6%`) | `833 → 642 h` (`-22.9%`) | `19.5 → 21.0 km/h` | `48.5 → 46.2` | `66.1 → 68.5 s` |

### Key findings (including what failed)

1. **Fair coordination beats stealing green (`EXP-02` vs `EXP-01`):** Taking `15s` from side streets looks good for cars, but pushes longer queues onto cross-streets (`+7.0%`) and makes pedestrians wait longer (`+7.5%`), while still losing to fair coordination on person-hours. Fair coordination speeds up Corredor ABD (`+7.4%`), cuts side queues (`-6.6%`), and leaves pedestrians unchanged.
2. **Active bus priority did not speed up segregated northbound trolleybuses (`EXP-04` vs `EXP-02`):** Across 20 paired seeds, queue-guarded bus priority gave zero speed gain to segregated northbound ABD buses (`-0.09 ± 0.13 km/h`). Its delay drop came from extending green for cars and mixed-lane southbound buses at a `+2.5s` pedestrian cost.
3. **Syncing beats partial staggering alone, and combining both cuts delay in half (`EXP-06`):** Shifting ~1 in 10 corridor cars by ±15 minutes alone trails coordination (`-11.3%` vs `-26.7%` person-hours), but stacking both cuts delay to `-51.6%` vehicle-hours / `-39.5%` person-hours.
4. **Hard volume ceiling (`EXP-07/08`):** Under `+25%` car demand, even the best controller stays `+61%` worse than the unsynced baseline.
5. **Safety audit transparency:** `140/140` committed normal runs (`seeds 42..61`) finished with `0` teleports and `0` collisions (`--collision.check-junctions true`, CONTRAN pedestrian clearance, ITE red clearance). On `140` fresh holdout seeds (`62..81`), `138/140` were clean (`~1–1.5%` residual SUMO geometry overlap rate), and `1.25×` oversaturation produced `4/40` spillback/side-swipe collisions.

Happy to contribute this to a `Tokens4Humanity/traffic` repository — and calibrate it against real Santo André DET counts as soon as LAI `#12001820269` arrives (or pair it with another city that already publishes open loop-detector counts).
