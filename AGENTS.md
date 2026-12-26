# AGENTS.md — Working Rules for AI Agents & Contributors

This repository is an open-science traffic engineering project seeded for [Tokens4Humanity Discussion #2](https://github.com/orgs/Tokens4Humanity/discussions/2). Follow these rules on every change.

## Standard Validation Command

Always run after any code, network, demand, signal, or UI change:
```bash
uv run pytest -q && uv run python scripts/verify_experiments.py
```

If you modify `src/signals.py`, `src/demand.py`, or `src/run_experiments.py`, re-run the full 3-seed suite and refresh `web/data.js` and screenshots before concluding:
```bash
uv run python -m src.run_experiments --seeds 42,43,44
uv run python scripts/export_web_data.py
uv run python scripts/capture_screenshots.py
uv run pytest -q && uv run python scripts/verify_experiments.py
```

## Non-Negotiable Engineering Invariants

1. **No reward-hacking:** Never delete, skip, weaken, or narrow assertions in `tests/test_simulation.py` or `scripts/verify_experiments.py`.
2. **Fixed controls:** `EXP-00` through `EXP-04` MUST use the exact same `.net.xml` and exact same `total_trips`, `car_total_trips`, `bus_trips`, and `ped_trips`.
3. **Zero hidden teleports:** Valid scenarios (`EXP-00..04`) MUST finish with `teleports == 0` and `collisions == 0`. Never raise `--time-to-teleport` to infinity to hide gridlock.
4. **Spillover honesty:** Every experiment MUST measure cross-street max queue, cross-street mean delay, and pedestrian waiting time alongside corridor throughput. Always keep `EXP-01` (naive green steal) and `EXP-05` (1.25× saturation stress test) in the published ledger.
5. **Epistemic transparency:** Label real primary data (`Observed` / `Measured`) separately from calibrated placeholders (`ASSUMPTION (Pending DET e-SIC counts)`).
6. **Lightweight web viewer:** Keep `web/` pure static HTML/CSS/JS with zero external build tools and zero runtime CDN dependencies; verify rendered desktop and mobile screenshots with vision inspection whenever `web/` changes.
7. **Secrets & privacy:** Never commit credentials, tokens, or raw media containing faces or license plates.
