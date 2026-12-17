"""The slim database shipped to Vercel (deploy/olist.runtime.db.gz) answers exactly like the full one.

1. Every table the runtime code reads is kept by deploy/build_runtime_db.py.
2. A battery covering all 12 tools runs once on data/olist.db and once on the unpacked slim copy, each in its
   own process (so no query cache is shared), and the results must be identical.
"""

from __future__ import annotations

import gzip
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "deploy"))
from build_runtime_db import KEEP  # noqa: E402

PACKED = REPO / "deploy" / "olist.runtime.db.gz"
FULL = REPO / "data" / "olist.db"

QUESTIONS = [
    "Show monthly revenue for 2017",
    "Top 10 categories by revenue",
    "Which states have the worst on-time delivery?",
    "Do sellers with faster delivery get better reviews?",
    "What share of payments are credit card vs boleto?",
    "Give me an overview of the business",
    "Top sellers by revenue in 2018",
    "Review score distribution for health beauty",
    "Revenue by state in 2017",
    "Average order value by month in 2018",
    "Orders by day of week",
    "Compare revenue May 2018 vs April 2018",
    "How many customers ordered more than once?",
    "Order status breakdown",
    "Payment installments breakdown",
    "Average delivery time by state",
    "Top categories in AL",
    "Revenue in SP vs RJ in 2018",
]

DUMP = r"""
import json, sys
from backend.engine.parser import parse
from backend.tools.registry import run_tool
out = {}
for q in json.loads(sys.argv[1]):
    plan = parse(q).plan
    if plan is None:
        out[q] = None
        continue
    r = run_tool(plan.tool, plan.args)
    out[q] = {"tool": plan.tool, "rows": r.rows, "summary": r.summary}
print(json.dumps(out, sort_keys=True, default=str))
"""


def test_keep_covers_every_runtime_table():
    src = "\n".join(p.read_text(encoding="utf-8") for p in (REPO / "backend").rglob("*.py") if p.name != "loader.py")
    used = set(re.findall(r"\b(?:FROM|JOIN)\s+([a-z_]+)", src))
    app_tables = {"turns", "pins", "sqlite_master"}
    ctes = set(re.findall(r"\b([a-z_]+)\s+AS\s*\(", src))  # WITH x AS (...) names
    missing = used - KEEP - app_tables - ctes
    assert not missing, f"runtime code reads tables that the slim database drops: {sorted(missing)}"


def _dump(data_dir: Path) -> dict:
    env = {**os.environ, "DATA_DIR": str(data_dir), "AGENT_MODE": "offline", "WARM_UP": "false", "DATABASE_URL": "", "POSTGRES_URL": ""}
    res = subprocess.run(
        [sys.executable, "-c", DUMP, json.dumps(QUESTIONS)], cwd=REPO, env=env, capture_output=True, text=True, timeout=600
    )
    assert res.returncode == 0, res.stderr[-2000:]
    return json.loads(res.stdout.strip().splitlines()[-1])


@pytest.mark.realdata
def test_slim_database_gives_identical_answers(tmp_path):
    if not (PACKED.exists() and FULL.exists()):
        pytest.skip("needs data/olist.db and deploy/olist.runtime.db.gz")
    slim = tmp_path / "slim"
    slim.mkdir()
    with gzip.open(PACKED) as f, open(slim / "olist.db", "wb") as g:
        shutil.copyfileobj(f, g, 1 << 22)
    full, small = _dump(FULL.parent), _dump(slim)
    answered = [q for q, v in full.items() if v]
    tools = {full[q]["tool"] for q in answered}
    assert len(tools) >= 9, f"battery should exercise most tools, got {sorted(tools)}"
    for q in QUESTIONS:
        assert full[q] == small[q], q


SNAPSHOT = REPO / "public" / "assets" / "data" / "info.json"

INFO = r"""
import json
from backend.main import info
d = info()
d.pop("llm", None)
print(json.dumps(d, sort_keys=True))
"""


def test_start_screen_snapshot_matches_live_info(tmp_path):
    """public/assets/data/info.json must equal /api/info (minus the llm flag); rebuild it with deploy/build_runtime_db.py.

    Runs in CI too: without data/olist.db it uses the slim database shipped in the repo, which gives identical
    answers (test_slim_database_gives_identical_answers).
    """
    if FULL.exists():
        data_dir = FULL.parent
    elif PACKED.exists():
        data_dir = tmp_path
        with gzip.open(PACKED) as f, open(tmp_path / "olist.db", "wb") as g:
            shutil.copyfileobj(f, g, 1 << 22)
    else:
        pytest.skip("needs data/olist.db or deploy/olist.runtime.db.gz")
    env = {**os.environ, "DATA_DIR": str(data_dir), "AGENT_MODE": "offline", "WARM_UP": "false", "DATABASE_URL": "", "POSTGRES_URL": ""}
    res = subprocess.run([sys.executable, "-c", INFO], cwd=REPO, env=env, capture_output=True, text=True, timeout=300)
    assert res.returncode == 0, res.stderr[-2000:]
    live = json.loads(res.stdout.strip().splitlines()[-1])
    assert json.loads(SNAPSHOT.read_text(encoding="utf-8")) == live, "stale snapshot: run python deploy/build_runtime_db.py"
