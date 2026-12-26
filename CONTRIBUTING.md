# Contributing

Anyone with a GitHub account can contribute — you can bring a local traffic count, fix an OpenStreetMap lane/turn tag, verify a bus schedule, challenge a model assumption, or improve a signal controller.

This project follows [Tokens4Humanity's organization guidelines](https://github.com/Tokens4Humanity/.github/blob/main/CONTRIBUTING.md) and [`RESEARCH_CHARTER.md`](RESEARCH_CHARTER.md).

## Good First Contributions

1. **Replace assumed volumes with measured counts:** File or share DET e-SIC counts for Av. Pereira Barreto (or anonymized 15-min classified counts collected outside Dec/Jan/Jul vacation months per Santo André RIT rev.18).
2. **Audit OSM geometry:** Check lane counts, turn bans, and Corredor ABD median busway connections in `net/pereira_barreto.net.xml` against street-level reality.
3. **Add SATrans municipal buses:** Parse official SATrans timetables into a clean open JSON/GTFS supplement for Av. Pereira Barreto.
4. **Test another controller or city:** Try `MAXBAND` two-way green wave offsets, evening peak (`17:00–19:00`), or replicate the pipeline on Av. Dom Pedro II or another city with open loop-detector counts.

## Pull Request Checklist

1. Run the full verification gate locally before opening a PR:
   ```bash
   uv run pytest -q && uv run python scripts/verify_experiments.py
   ```
2. **Visual changes require screenshots:** Attach desktop and mobile screenshots of `web/index.html` (`uv run python scripts/capture_screenshots.py`) to your PR description.
3. **Label observations vs assumptions:** Never present synthetic volumes as measured counts. Include units, seeds (`≥ 3`), and negative results.
4. **Privacy & secrets:** Never commit API keys, credentials, or raw video/photos containing identifiable faces or license plates.
5. **No gaming tests:** Do not delete, skip, weaken, or narrow assertions in `tests/` or `scripts/verify_experiments.py` to make a run pass.
