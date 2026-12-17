"""SQLite connections.

Analytics queries use read-only connections (``mode=ro``) so no query path can
modify the dataset. The loader and the app store use read-write connections.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from backend.core.config import settings


def _configure(conn: sqlite3.Connection) -> sqlite3.Connection:
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 5000")
    conn.execute("PRAGMA temp_store = MEMORY")
    conn.execute("PRAGMA cache_size = -16000")
    return conn


def connect_readonly(path: str | Path | None = None) -> sqlite3.Connection:
    db_path = Path(path or settings.db_path).resolve()
    if not db_path.exists():
        raise FileNotFoundError(f"Database not found at {db_path}. Run `python -m backend.db.setup` first.")
    conn = sqlite3.connect(f"{db_path.as_uri()}?mode=ro", uri=True, check_same_thread=False)
    _configure(conn)
    conn.execute("PRAGMA query_only = ON")
    conn.set_authorizer(_deny_attach_and_pragma)
    return conn


def _deny_attach_and_pragma(action: int, *_: object) -> int:
    if action in (sqlite3.SQLITE_ATTACH, sqlite3.SQLITE_DETACH, sqlite3.SQLITE_PRAGMA):
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


def connect_readwrite(path: str | Path) -> sqlite3.Connection:
    db_path = Path(path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False, timeout=10.0)
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA synchronous = NORMAL")
    return _configure(conn)


@contextmanager
def analytics_connection() -> Iterator[sqlite3.Connection]:
    conn = connect_readonly()
    try:
        yield conn
    finally:
        conn.close()
