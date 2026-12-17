"""Write ``public/assets/data/info.json``: a static copy of what ``/api/info`` returns for the start screen.

The dataset never changes while the app runs, so the start screen (order count, starter questions, sparklines
and the year ring) can draw from this file, which the CDN serves at once, instead of waiting for a cold server.
The page still asks ``/api/info`` afterwards and uses the live answer (which also says whether a language
model is configured). ``tests/test_runtime_db.py`` checks that this file matches the live endpoint.

Usage: python deploy/build_info_snapshot.py   (rerun when the starter questions change; build_runtime_db.py also runs it)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "public" / "assets" / "data" / "info.json"
sys.path.insert(0, str(ROOT))


def snapshot() -> dict:
    from backend.main import info

    data = info()
    data.pop("llm", None)  # server configuration, not data: only the live endpoint can say
    return data


def main() -> int:
    data = snapshot()
    if not data.get("dataset") or not data.get("trends"):
        print("No dataset summary: build data/olist.db first (python -m backend.db.setup).")
        return 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, separators=(",", ":"), sort_keys=True) + "\n", encoding="utf-8")
    print(f"{OUT} {OUT.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
