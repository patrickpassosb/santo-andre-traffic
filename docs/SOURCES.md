# Sources, Assumptions & Known Limitations

Every primary source below was fetched and verified on **2026-12-26**. Code licensing (`Apache-2.0`) does not grant redistribution rights beyond each upstream dataset's own license (see [`NOTICE`](../NOTICE)).

---

## 1. Observed Primary Sources

| Data Layer | Epistemic Label | Primary Source URL | Verified Snapshot / Details | Limitations |
|---|---|---|---|---|
| **Road Geometry & Traffic Signals** | `Observed` | [OpenStreetMap Overpass API](https://overpass-api.de/api/interpreter) | `data/raw/pereira_barreto.osm` (`1,296,699` bytes, `sha256: 473111a86dc3...`), bbox `(-23.6872, -46.5505, -23.6660, -46.5295)` | OSM maps the central Corredor ABD median one-way NB north of `S08`, and omits `highway=traffic_signals` on two internal median nodes at `S08` (see §2). |
| **Metropolitan / Corredor ABD Buses** | `Observed` (schedules & station coords) / `ASSUMPTION` (propulsion mix) | [ARTESP Dados Abertos — GTFS](https://dadosabertos.artesp.sp.gov.br/dataset/92e8bb31-df66-4700-ad9a-42a48f04fb7f) ([ZIP](https://dadosabertos.artesp.sp.gov.br/dataset/92e8bb31-df66-4700-ad9a-42a48f04fb7f/resource/061f18c6-e294-42ca-92ce-52d3030ee12d/download/artesp_gtfs.zip)) | Updated `2026-12-03` (`46.6 MB`, `sha256: 906ef1c88c4c...`). Strictly filtered to stops whose `stop_name` matches `Pereira Barreto` or `Parada Metropolitana`: **21 stops**, **6 routes** (`285, 286, 287, 287PIR, 287UBUS` trunk + `196` mixed), **172** weekday `07:00–09:00` trips (`93` in `07:00–08:00`, `service_id=WD`). | GTFS omits vehicle propulsion (Next Mobilidade runs a mixed trolleybus/articulated BRT fleet on ABD); SATrans municipal lines have no public GTFS feed ([checked here](https://satrans.santoandre.sp.gov.br/portal/dados-abertos)). |
| **Santo André Signal Infrastructure & Speed Benchmarks** | `Observed` | [PlanMob Santo André Executive Summary PDF](https://web.santoandre.sp.gov.br/imgeditor/file/SMU/PlanMob%20Santo%20Andre%CC%81%20-%20Suma%CC%81rio%20Executivo%20(pg%20dupla%20-%20%20internet).pdf) & [Lei 10.736/2023](https://portais.santoandre.sp.gov.br/observatoriomob/wp-content/uploads/sites/14/2024/10/Lei-10.736_2023-PlanMob-Santo-Andre.pdf) | **22%** of traffic signals centralized; **10%** real-time; **117 (39%)** operated by 3 contractors; **51** classified count stations used in PlanMob calibration. Avg speeds: municipal bus **14.76 km/h**, intermunicipal **13.13 km/h**, Corredor ABD **18.30 km/h**, train **31.66 km/h**, citywide peak auto **33.84 km/h**. | Citywide averages; per-station raw CSVs are not embedded in the summary PDF. |
| **Active Electronic Enforcement Sensors** | `Observed` | [Equipamentos de Fiscalização Eletrônica PDF (Sept 2026)](https://portais.santoandre.sp.gov.br/observatoriomob/wp-content/uploads/sites/14/2026/09/Portal-do-Transito-Equipamentos-de-Fiscalizacao-Eletronica.pdf) | Confirms 5 fixed enforcement sites directly on Av. Pereira Barreto (`Rua Caminho do Pilar` ×2, `Rua Ibiapava`, `Rua Thales dos Santos Freire`, `Av. Lauro Gomes`). | Lists sensor locations only; hourly counts require e-SIC. |
| **DET Traffic Counting Standard** | `Observed` | [Roteiro RIT rev.18 PDF (Mar 2025)](https://portais.santoandre.sp.gov.br/observatoriomob/wp-content/uploads/sites/14/2025/03/Roteiro-RIT-rev18.pdf) | Requires 15-min classified counts (`bike/moto/car/bus/truck`), accepts video/camera counts, and **excludes Dec, Jan, and Jul** (school vacations) from typical-weekday baselines. | Means DIY counts collected in Dec/Jan must be marked `holiday-week sample`. |
| **Regional OD Microdata** | `Observed` | [Metrô-SP OD 2023 Annexes](https://transparencia.metrosp.com.br/dataset/pesquisa-origem-e-destino-2023-anexos) ([`Site_190225_PesquisaOD2023.zip`](https://transparencia.metrosp.com.br/sites/default/files/Site_190225_PesquisaOD2023.zip)) | Official RMSP/Santo André zone-level trip tables. | Macro zone demand, not intersection turning movements. |
| **External Real-World Benchmarks** | `Observed` | [Google Research Project Green Light](https://sites.research.google/gr/greenlight/) | Reports up to **30% reduction in vehicle stops** and **10% reduction in intersection emissions** across 100+ cities (incl. Rio de Janeiro, 1.2B monthly crossings). | Used strictly as an external sanity check, never as an input parameter. |

---

## 2. Explicit Assumptions & OSM-to-SUMO Topology Notes (`v0.4`)

Every modeling choice below is logged transparently so reviewers can audit or replace it:

1. **Car, Pedestrian & Transit Occupancy — `UNCALIBRATED ASSUMPTION (Pending DET e-SIC protocol 12001820269)`:**
   - Measured 1-hour `07:00–08:00` demand (following a 15-min warm-up `[0, 900s)`): `640` NB corridor cars (`1/6 ≈ 16.7%` taking direct off-avenue exits at `S01, S05, S08`), `540` SB corridor cars (`1/6 ≈ 16.7%` taking direct off-avenue exits at `S03, S05, S06`), `760` cross-street cars distributed evenly across `21` verified routes on `7` signalized cross-street junctions (`S01, S02, S03, S05, S06, S07, S09`; `1,940` total cars), `240` crossing pedestrians distributed evenly (`30/h` each) across `24` verified routes at **all `8` pedestrian-signalized intersections** (`S01, S03, S04, S05, S06, S07, S08, S09`; `S02` has 0 crossings in OSM), plus `93` **observed** ARTESP transit departures (`86` Corredor ABD trunk departures on `285, 286, 287, 287PIR, 287UBUS` + `7` mixed avenue route `196` departures = `2,273` measured trips).
   - Arrival profile: `65%` concentrated in the core 30-min morning rush surge (`07:15–07:45`), `35%` in the shoulders. In `EXP-05` and `EXP-06`, peak-out staggering uses an isolated RNG (`seed + 10_000`, preserving Common Random Numbers for bus dwells and pedestrian departures) to move `15%` of **all** corridor cars (`177` cars ≈ `23%` of core-peak corridor departures; cross-street cars untouched) into the `07:00–07:15` and `07:45–08:00` shoulders. Real-world achievability of a shift that large is not modeled.
   - Occupancy sensitivity (`ASSUMPTION`): always reported alongside **unweighted vehicle-hours by mode**, using `1.3` pax/car, `35.0` pax/mixed bus, `1.0` pax/pedestrian, and 3 directional Corredor ABD tiers: **`low` (`40` NB / `25` SB)**, **`mid` primary (`70` NB / `40` SB)**, and **`high` (`110` NB / `60` SB)**.
   - Articulated trunk bus physics (`ASSUMPTION`): `18.5 m` length, `1.05 m/s²` accel, `3.0 m/s²` decel, stochastic boarding dwell `16–28s` at the 4 GPS-snapped real `Parada Metropolitana` stations (`Pilar, Estela, Gilda, Paraíso`; `62 m` bus-bay pocket on `>= 80 m` blocks so back-to-back buses do not overhang upstream junctions).
   - **No calibration claimed:** Baseline (`EXP-00`) uses hypothetical unsynced `120s` CONTRAN-compliant timings and uncalibrated volumes; real calibration awaits DET's 51 PlanMob stations and live signal plans.
2. **OSM / `netconvert` Signal & Geometry Notes (`v0.4`):**
   - **Active signal inventory:** `9` active signals (`S01..S09`, noting `S04` is a mid-block pedestrian crossing 24 m from `S03`, now serving `30` crossing pedestrians/h) plus `S10` (an uncontrolled 2-link permanent-green end node).
   - **Zero-foe 100%-coverage DSATUR staging + CONTRAN Vol. V clearance:** Every generated stage is statically verified against SUMO's `<request foes>` matrix + shared target lanes (**0 conflicts**, **100% of links served**, including all `S08` links and all crosswalks). Pedestrian stages emit `>= 6s` walk green followed by `ceil(crossing_len / 1.1 m/s)` Flashing Don't Walk red clearance + `3s` yellow + geometry-aware physical all-red clearance (`max(3s, ceil(max_drop_via / 11 m/s) - 3s)`), giving wide joined clusters like `S05` (`79–101 m` internal crossing lanes) the exact physical clearance interval required to avoid trapped cross-street vehicles.
   - **100% pure Corredor ABD NB spine vs OSM SB mapping gap:** Northbound (`286526565#1 → 730913826#1`, `25` consecutive pure bus-only edges, `3,013 m`), OpenStreetMap maps a continuous median busway. Southbound, OSM maps the central median as one-way NB north of `Rua Caminho do Pilar` (`S08`), so SB trunk buses run on parallel `Av. Pereira Barreto` SB mixed car lanes. **Therefore SB ABD speed in this model measures mixed car-lane congestion, not a segregated busway** (the real Corredor ABD operates southbound in a dedicated lane too).
   - **Unsignalized OSM median crossing nodes (`6814331717`, `6814331729`, `1389045578`):** OSM omits `highway=traffic_signals` on two internal median nodes inside `S08` (`Rua Caminho do Pilar / Rua Thales dos Santos Freire`) and one cut-through north of `S05`. While all `36` signalized links of `S08` receive legal conflict-free green phases and `S08` carries both direct NB turn exits and `30` crossing pedestrians/h, synthetic cross-street vehicle demand is placed on the `7` signalized cross-street junctions (`S01, S02, S03, S05, S06, S07, S09`) whose cross paths do not traverse untagged median nodes.

---

## 3. Filed e-SIC / LAI Request (Prefeitura de Santo André)

**Status:** Filed on **2026-12-26** via Prefeitura de Santo André Portal de Serviços (`341.010 - Lei de Acesso à Informação`)
- **Protocol number:** `12001820269`
- **Legal response deadline:** `2027-01-26` (20 business days)
- **Target department:** Secretaria de Mobilidade Urbana / Departamento de Engenharia de Tráfego (DET)
- **Attachment included:** `docs/figures/web-desktop.png`

Request text submitted:

> **Assunto:** Solicitação de dados abertos de contagens volumétricas de tráfego e planos semafóricos (PlanMob / Av. Pereira Barreto) — LAI nº 12.527/2011
>
> Prezados(as), com fundamento na Lei nº 12.527/2011, solicito em formato aberto legível por máquina (CSV/XLSX/JSON, sem dados pessoais ou placas) para pesquisa aberta de mobilidade urbana:
> 1. As planilhas de **contagens volumétricas classificadas dos 51 postos de contagem** utilizadas no PlanMob Santo André (Lei nº 10.736/2023), em especial os postos na **Av. Pereira Barreto** e vias transversais;
> 2. Série histórica agregada (1 semana típica fora de férias escolares, intervalos de 15 ou 60 minutos, por faixa/sentido) dos equipamentos eletrônicos instalados na **Av. Pereira Barreto** (`Rua Caminho do Pilar`, `Rua Ibiapava`, `Rua Thales dos Santos Freire`, `Av. Lauro Gomes`);
> 3. **Tempos de ciclo, fases e defasagens (offsets)** vigentes dos controladores semafóricos nesse trecho nos horários de pico (07h–09h e 17h–19h).
