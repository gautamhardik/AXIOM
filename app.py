"""Vercel entrypoint.

Ships a slim copy of the analytics database, ``deploy/olist.runtime.db.gz`` (55 MB; only the tables the app
queries, built by ``deploy/build_runtime_db.py``), because a Vercel upload is capped at 100 MB. On a cold
start it is unpacked once into ``/tmp``, the only writable disk on Vercel (about 0.6 s locally).
Conversation turns and pins go to Postgres (``DATABASE_URL``, Neon), so nothing is lost with the instance.
Locally and in Docker, run ``uvicorn backend.main:app`` as before; this file is not used there.
"""

from __future__ import annotations

import gzip
import os
import shutil
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PACKED = HERE / "deploy" / "olist.runtime.db.gz"
DATA = Path(os.environ.setdefault("DATA_DIR", "/tmp/axiom"))  # noqa: S108 - Vercel's only writable path
os.environ.setdefault("TRUST_PROXY_HEADERS", "true")  # Vercel sets X-Forwarded-For / -Proto itself

_t0 = time.perf_counter()
target = DATA / "olist.db"
if not target.exists() and PACKED.exists():
    DATA.mkdir(parents=True, exist_ok=True)
    part = target.with_suffix(".part")
    with gzip.open(PACKED) as src, open(part, "wb") as dst:
        shutil.copyfileobj(src, dst, 1 << 22)
    part.replace(target)  # atomic: a half-written file is never seen as the database

_t1 = time.perf_counter()
from backend.main import app  # noqa: E402

print(f"cold start: unpack {(_t1 - _t0):.2f}s, import {(time.perf_counter() - _t1):.2f}s", flush=True)  # noqa: T201

__all__ = ["app"]
