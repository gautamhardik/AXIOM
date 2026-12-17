"""Build the slim database that the Vercel deployment ships (``deploy/olist.runtime.db.gz``).

The full ``data/olist.db`` (230 MB) also holds the raw Olist tables that are only needed to build the
fact tables. At run time the app queries just the tables in KEEP, so the deployed copy drops the rest,
(118.6 MB instead of 230 MB, mostly ID indexes). Gzipped it is 55 MB, under Vercel's 100 MB upload cap,
and unpacks in about half a second on a cold start (the earlier xz copy of the full file took 6.4 s on Vercel).

It also rewrites the start-screen snapshot (``deploy/build_info_snapshot.py``), so one command refreshes
every file the deployment ships from the data.

Usage: python deploy/build_runtime_db.py   (after ``python -m backend.db.setup``; rerun when the data changes)
"""

from __future__ import annotations

import gzip
import shutil
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data" / "olist.db"
OUT = ROOT / "deploy" / "olist.runtime.db.gz"
# Every table the runtime code reads (backend/tools/*.py); checked by tests/test_runtime_db.py.
KEEP = {"fact_orders", "fact_items", "sellers", "products", "order_reviews", "order_payments", "dataset_info"}


def main() -> int:
    if not SRC.exists():
        print(f"No database at {SRC}. Run `python -m backend.db.setup` first.")
        return 1
    tmp = ROOT / "deploy" / "olist.runtime.tmp"
    tmp.unlink(missing_ok=True)
    src = sqlite3.connect(f"{SRC.as_uri()}?mode=ro", uri=True)
    dst = sqlite3.connect(tmp)
    src.backup(dst)
    src.close()
    tables = [r[0] for r in dst.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
    missing = KEEP - set(tables)
    if missing:
        print(f"Missing tables in {SRC}: {sorted(missing)}")
        return 1
    for t in tables:
        if t not in KEEP:
            dst.execute(f'DROP TABLE "{t}"')
    dst.execute("PRAGMA journal_mode = DELETE")  # a single self-contained file, no -wal sidecar
    dst.commit()
    dst.execute("VACUUM")
    dst.close()
    part = OUT.with_name(OUT.name + ".part")
    with open(tmp, "rb") as f, gzip.GzipFile(part, "wb", compresslevel=6, mtime=0) as g:
        shutil.copyfileobj(f, g, 1 << 20)
    part.replace(OUT)
    tmp.unlink()
    print(f"{OUT} {OUT.stat().st_size / 1e6:.1f} MB, tables: {sorted(KEEP)}")
    import build_info_snapshot  # same folder

    return build_info_snapshot.main()


if __name__ == "__main__":
    sys.exit(main())
