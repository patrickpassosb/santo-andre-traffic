#!/usr/bin/env python3
"""
Export results/summary.json into web/data.js so web/index.html works seamlessly
both via `python3 -m http.server` AND when opened directly via file:// with zero build step.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUMMARY_PATH = ROOT / "results" / "summary.json"
OUT_JS = ROOT / "web" / "data.js"


def main() -> int:
    data = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    OUT_JS.parent.mkdir(parents=True, exist_ok=True)
    payload = (
        "// Auto-generated from results/summary.json by scripts/export_web_data.py\n"
        "window.CORRIDOR_SUMMARY = "
        + json.dumps(data, indent=2, ensure_ascii=False)
        + ";\n"
    )
    OUT_JS.write_text(payload, encoding="utf-8")
    print(f"Exported {OUT_JS} ({OUT_JS.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
