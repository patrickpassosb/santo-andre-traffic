# AGENTS.md — Working Rules for AI Agents & Contributors

This repository is an open-science traffic engineering project seeded for [Tokens4Humanity Discussion #2](https://github.com/orgs/Tokens4Humanity/discussions/2). Follow these rules on every change.

## Standard Validation Command

Always run after any code, network, demand, signal, or UI change:
```bash
uv run pytest -q && uv run python scripts/verify_experiments.py
```

If you modify `scripts/build_network.py`, `src/signals.py`, `src/demand.py`, or `src/run_experiments.py`, re-run the full **10-seed (`42..51`, 90-run)** suite and refresh `web/data.js` and screenshots before concluding:
```bash
uv run python scripts/build_network.py
uv run python -m src.run_experiments
uv run python scripts/export_web_data.py
uv run python scripts/capture_screenshots.py
uv run pytest -q && uv run python scripts/verify_experiments.py
```

## Non-Negotiable Engineering Invariants

1. **No reward-hacking:** Never delete, skip, weaken, or silently tune thresholds or assertions in `tests/test_simulation.py` or `scripts/verify_experiments.py`. Tests must verify physical mechanisms, safety invariants, and data contracts — never assert desired policy outcomes.
2. **Fixed matched controls & Common Random Numbers:** `EXP-00` through `EXP-06` MUST use the exact same `.net.xml` and exact same `total_trips` (`2,273`), `car_total_trips`, `trolleybus_trips`, `mixed_bus_trips`, and `ped_trips`. `EXP-07` and `EXP-08` MUST share identical `1.25×` demand (`2,758` trips). Staggering MUST use an isolated RNG so bus dwells and pedestrian departures stay identical per seed (CRN).
3. **Strict per-run safety & completeness on committed seeds:** Every SUMO run MUST enable `--collision.check-junctions true`. All 70 committed normal-demand runs (`EXP-00..06`, seeds `42..51`) MUST finish with `teleports == 0`, `collisions == 0`, `unfinished_measured == 0`, and `uninserted_vehicles == 0` (note: an independent 70-run fresh-seed audit on seeds `52..61` still observed `1/70` joined-junction collision at `S03`, which must remain disclosed rather than claiming universal zero crashes). All 90 runs (including `EXP-07..08`) MUST finish with `unfinished_measured == 0` and `uninserted_vehicles == 0`. Never raise `--time-to-teleport` to infinity to hide gridlock.
4. **Spillover, directional & null-result honesty:** Every experiment MUST report unweighted vehicle-hours lost by mode/direction, 3-tier directional occupancy sensitivity (`40/25`, `70/40`, `110/60`), separate NB and SB speeds (flagging that OSM maps the central Corredor ABD median one-way NB north of `S08`), cross-street max queue, approximate corridor pedestrian wait, and paired 95% CIs. Always publish negative, upper-bound, and inconclusive findings (`EXP-01` green-steal spillover, `EXP-04` no Corredor ABD speed gain & inconclusive person-hours from TSP, `EXP-05` full-peak-flattening upper-bound stagger ablation, `EXP-07/08` saturation ceiling).
5. **Epistemic transparency:** Label real primary data (`Observed` / `Measured`) separately from uncalibrated assumptions (`UNCALIBRATED ASSUMPTION (Pending DET e-SIC protocol 12001820269)`). Never describe the hypothetical `offset=0s` baseline as live city timing, and never claim SUMO collision checks certify real-world road safety.
6. **Lightweight web viewer:** Keep `web/` pure static HTML/CSS/JS with zero external build tools and zero runtime CDN dependencies; verify rendered desktop and mobile screenshots with vision inspection whenever `web/` changes.
7. **Secrets & privacy:** Never commit credentials, tokens, or raw media containing faces or license plates.
