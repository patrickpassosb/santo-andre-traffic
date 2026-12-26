# Sources, Assumptions & Known Limitations

Every primary source below was fetched and verified on **2026-12-26**. Code licensing (`Apache-2.0`) does not grant redistribution rights beyond each upstream dataset's own license (see [`NOTICE`](../NOTICE)).

---

## 1. Observed Primary Sources

| Data Layer | Epistemic Label | Primary Source URL | Verified Snapshot / Details | Limitations |
|---|---|---|---|---|
| **Road Geometry & Traffic Signals** | `Observed` | [OpenStreetMap Overpass API](https://overpass-api.de/api/interpreter) | `data/raw/pereira_barreto.osm` (`1,296,699` bytes, `sha256: 473111a86dc3...`), bbox `(-23.6872, -46.5505, -23.6660, -46.5295)` | OSM exports require topology cleanup (documented in §2 below). |
| **Metropolitan / Corredor ABD Buses** | `Observed` | [ARTESP Dados Abertos — GTFS](https://dadosabertos.artesp.sp.gov.br/dataset/92e8bb31-df66-4700-ad9a-42a48f04fb7f) ([ZIP](https://dadosabertos.artesp.sp.gov.br/dataset/92e8bb31-df66-4700-ad9a-42a48f04fb7f/resource/061f18c6-e294-42ca-92ce-52d3030ee12d/download/artesp_gtfs.zip)) | Updated `2026-12-03` (`46.6 MB`, `sha256: 906ef1c88c4c...`). Filtered to Av. Pereira Barreto: **47 stops**, **9 routes** (`287, 285, 286, 366, 196, 287PIR, 151, 287UBUS, 027EX1`), **192** weekday `07:00–09:00` trips (`105` in `07:00–08:00`, `service_id=WD`). | Covers metropolitan/EMTU lines; SATrans municipal lines have no public GTFS feed ([checked here](https://satrans.santoandre.sp.gov.br/portal/dados-abertos)). |
| **Santo André Signal Infrastructure & Speed Benchmarks** | `Observed` | [PlanMob Santo André Executive Summary PDF](https://web.santoandre.sp.gov.br/imgeditor/file/SMU/PlanMob%20Santo%20Andre%CC%81%20-%20Suma%CC%81rio%20Executivo%20(pg%20dupla%20-%20%20internet).pdf) & [Lei 10.736/2023](https://portais.santoandre.sp.gov.br/observatoriomob/wp-content/uploads/sites/14/2024/10/Lei-10.736_2023-PlanMob-Santo-Andre.pdf) | **22%** of traffic signals centralized; **10%** real-time; **117 (39%)** operated by 3 contractors; **51** classified count stations used in PlanMob calibration. Avg speeds: municipal bus **14.76 km/h**, intermunicipal **13.13 km/h**, Corredor ABD **18.30 km/h**, train **31.66 km/h**, citywide peak auto **33.84 km/h**. | Citywide averages; per-station raw CSVs are not embedded in the summary PDF. |
| **Active Electronic Enforcement Sensors** | `Observed` | [Equipamentos de Fiscalização Eletrônica PDF (Sept 2026)](https://portais.santoandre.sp.gov.br/observatoriomob/wp-content/uploads/sites/14/2026/09/Portal-do-Transito-Equipamentos-de-Fiscalizacao-Eletronica.pdf) | Confirms 5 fixed enforcement sites directly on Av. Pereira Barreto (`Rua Caminho do Pilar` ×2, `Rua Ibiapava`, `Rua Thales dos Santos Freire`, `Av. Lauro Gomes`). | Lists sensor locations only; hourly counts require e-SIC. |
| **DET Traffic Counting Standard** | `Observed` | [Roteiro RIT rev.18 PDF (Mar 2025)](https://portais.santoandre.sp.gov.br/observatoriomob/wp-content/uploads/sites/14/2025/03/Roteiro-RIT-rev18.pdf) | Requires 15-min classified counts (`bike/moto/car/bus/truck`), accepts video/camera counts, and **excludes Dec, Jan, and Jul** (school vacations) from typical-weekday baselines. | Means DIY counts collected in Dec/Jan must be marked `holiday-week sample`. |
| **Regional OD Microdata** | `Observed` | [Metrô-SP OD 2023 Annexes](https://transparencia.metrosp.com.br/dataset/pesquisa-origem-e-destino-2023-anexos) ([`Site_190225_PesquisaOD2023.zip`](https://transparencia.metrosp.com.br/sites/default/files/Site_190225_PesquisaOD2023.zip)) | Official RMSP/Santo André zone-level trip tables. | Macro zone demand, not intersection turning movements. |
| **External Real-World Benchmarks** | `Observed` | [Google Research Project Green Light](https://sites.research.google/gr/greenlight/) | Reports up to **30% reduction in vehicle stops** and **10% reduction in intersection emissions** across 100+ cities (incl. Rio de Janeiro, 1.2B monthly crossings). | Used strictly as an external sanity check, never as an input parameter. |

---

## 2. Explicit Assumptions & OSM-to-SUMO Topology Fixes

Every modeling choice below is logged transparently so reviewers can audit or replace it:

1. **Car & Pedestrian Volumes — `ASSUMPTION (Pending DET e-SIC counts)`:**
   - Baseline `07:00–08:00` demand: `640` NB corridor cars, `540` SB corridor cars, `760` cross-street cars across 13 verified cross-street routes (`1,940` total cars), `240` crossing pedestrians, plus `105` **observed** ARTESP buses (`2,285` total trips).
   - Arrival profile: `65%` concentrated in the core 30-min morning rush surge (`07:15–07:45`), `35%` in the shoulders.
   - Occupancy weights (`ASSUMPTION`): `1.3` pax/car, `45.0` pax/bus, `1.0` pax/pedestrian.
   - Calibration check: produces `EXP-00` bus commercial speed of **`18.75 ± 0.28 km/h`**, closely matching PlanMob's observed Corredor ABD speed (`18.30 km/h`).
2. **OSM / `netconvert` Artifacts Caught and Fixed:**
   - **Broken 252s raw cycle at `S08` (Rua Caminho do Pilar / Rua Thales dos Santos Freire):** Raw `netconvert` generated 28 phases totaling `252.0s`. Normalized all 10 corridor signals to an exact `90.0s` arterial cycle with safe `3s` yellow + `1s` all-red clearance intervals (`src/signals.py`).
   - **Divided-boulevard NB/SB phase split at `S05` & `S08`:** Joining dual carriageways separated by the Corredor ABD median caused `netconvert` to serialize NB straight and SB straight into separate phases (~20s green each). Combined strictly non-conflicting straight-through carriageways (`nb_thru | sb_thru`, zero conflicting turns, verified `collisions == 0` in SUMO) into a single simultaneous arterial green stage.
   - **Slip-ramp exclusion:** Excluded `Acesso Avenida Pereira Barreto` (1-lane ramp) when tracing the continuous NB/SB spines (`scripts/build_network.py`).
   - **Micro-stub cross-route filter:** Excluded cross-street routes containing median micro-stub edges `< 12 m` that caused artificial SUMO yield deadlocks inside joined multi-node junctions; retained `13` clean cross-street routes spanning the corridor's real cross-streets.
   - **Mixed-lane bus routing:** In this v0.1 baseline, ARTESP buses run on Av. Pereira Barreto with 4 realistic 18s boarding stops (`length >= 50m` edges) rather than the partially disconnected OSM median `Corredor ABD` SB segments; fixing OSM median connectivity and separating ABD vs mixed-traffic municipal buses is an explicit v0.2 contribution target.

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
