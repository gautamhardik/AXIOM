"""Application state: conversation turns and pinned answers.

Stored in ``data/app.db`` (SQLite) by default, or in Postgres (e.g. Neon) when
``DATABASE_URL`` is set. Postgres is needed on serverless hosts such as Vercel,
where local files live in ``/tmp``, are not shared between instances and are lost
when an instance is recycled; follow-up questions read the previous turn from here.

Both are keyed by a client-generated workspace id (a random UUID kept in the
browser). There are no user accounts; the id only separates browsers.
"""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any

from backend.core.config import settings
from backend.db.connection import connect_readwrite

SCHEMA = """
CREATE TABLE IF NOT EXISTS turns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    conversation_id TEXT NOT NULL,
    created_at REAL NOT NULL,
    question TEXT NOT NULL,
    slots TEXT,
    tool TEXT,
    args TEXT,
    answer TEXT
);
CREATE INDEX IF NOT EXISTS idx_turns_conv ON turns(session_id, conversation_id, id);
CREATE INDEX IF NOT EXISTS idx_turns_created ON turns(created_at);

CREATE TABLE IF NOT EXISTS pins (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL,
    title TEXT NOT NULL,
    question TEXT NOT NULL,
    plan TEXT NOT NULL,
    payload TEXT NOT NULL,
    UNIQUE(session_id, question)
);
CREATE INDEX IF NOT EXISTS idx_pins_session ON pins(session_id, id);
"""

# Same tables in Postgres: identity ids, double precision timestamps. Queries below are written once with
# ``?`` placeholders and portable SQL; ``_sql`` rewrites the placeholders for psycopg.
PG_SCHEMA = (
    SCHEMA.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY")
    .replace("created_at REAL", "created_at DOUBLE PRECISION")
    .replace("updated_at REAL", "updated_at DOUBLE PRECISION")
)

MAX_PINS = 50
MAX_TURNS_PER_SESSION = 2000


class Store:
    def __init__(self, path: Path | None = None, url: str | None = None):
        self.url = (url if url is not None else settings.database_url) or ""
        self.pg = self.url.startswith(("postgres://", "postgresql://"))
        self.path = Path(path or settings.app_db_path)
        self._lock = threading.Lock()
        self._conn: Any = None

    @property
    def backend(self) -> str:
        return "postgres" if self.pg else "sqlite"

    @property
    def conn(self) -> Any:
        if self._conn is None:
            if self.pg:
                import psycopg  # only needed when DATABASE_URL points at Postgres
                from psycopg.rows import dict_row

                # autocommit: every statement stands alone. prepare_threshold=None: Neon's pooled endpoint is PgBouncer.
                conn = psycopg.connect(self.url, autocommit=True, row_factory=dict_row, prepare_threshold=None, connect_timeout=10)
                for stmt in filter(str.strip, PG_SCHEMA.split(";")):
                    conn.execute(stmt)
                self._conn = conn
            else:
                self._conn = connect_readwrite(self.path)
                self._conn.executescript(SCHEMA)
        return self._conn

    def _sql(self, sql: str) -> str:
        return sql.replace("?", "%s") if self.pg else sql

    def _run(self, sql: str, params: tuple[Any, ...], fetch: bool) -> Any:
        with self._lock:
            for attempt in (0, 1):
                try:
                    cur = self.conn.execute(self._sql(sql), params)
                    rows = [dict(r) for r in cur.fetchall()] if fetch else None
                    if not self.pg:
                        self.conn.commit()  # also commits INSERT ... RETURNING read through fetch
                    return rows if fetch else cur
                except Exception as e:
                    # A serverless Postgres closes idle connections; reconnect once and retry.
                    if self.pg and attempt == 0 and type(e).__name__ in {"OperationalError", "InterfaceError"}:
                        self._close()
                        continue
                    raise
        raise AssertionError("unreachable")

    def _close(self) -> None:
        try:
            if self._conn is not None:
                self._conn.close()
        except Exception:  # noqa: BLE001, S110 - the connection is being replaced anyway
            pass
        self._conn = None

    def _exec(self, sql: str, params: tuple[Any, ...] = ()) -> Any:
        return self._run(sql, params, fetch=False)

    def _query(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        return self._run(sql, params, fetch=True)

    def ping(self) -> bool:
        try:
            self._query("SELECT 1 AS ok")
            return True
        except Exception:  # noqa: BLE001 - reported by /api/health
            return False

    # ---------------------------------------------------------------- turns
    def add_turn(
        self,
        session_id: str,
        conversation_id: str,
        question: str,
        slots: dict[str, Any] | None,
        tool: str | None,
        args: dict[str, Any] | None,
        answer: str | None,
    ) -> None:
        self._exec(
            "INSERT INTO turns (session_id, conversation_id, created_at, question, slots, tool, args, answer) VALUES (?,?,?,?,?,?,?,?)",
            (
                session_id,
                conversation_id,
                time.time(),
                question,
                json.dumps(slots) if slots else None,
                tool,
                json.dumps(args) if args is not None else None,
                answer,
            ),
        )

    def last_turn(self, session_id: str, conversation_id: str) -> dict[str, Any] | None:
        rows = self._query(
            "SELECT * FROM turns WHERE session_id = ? AND conversation_id = ? AND slots IS NOT NULL ORDER BY id DESC LIMIT 1",
            (session_id, conversation_id),
        )
        if not rows:
            return None
        row = rows[0]
        row["slots"] = json.loads(row["slots"]) if row["slots"] else None
        row["args"] = json.loads(row["args"]) if row["args"] else None
        return row

    def history(self, session_id: str, conversation_id: str, limit: int = 6) -> list[dict[str, Any]]:
        rows = self._query(
            "SELECT question, answer FROM turns WHERE session_id = ? AND conversation_id = ? ORDER BY id DESC LIMIT ?",
            (session_id, conversation_id, limit),
        )
        return list(reversed(rows))

    def asked(self, session_id: str, conversation_id: str) -> set[str]:
        rows = self._query(
            "SELECT question FROM turns WHERE session_id = ? AND conversation_id = ? ORDER BY id DESC LIMIT 200",
            (session_id, conversation_id),
        )
        return {r["question"].strip().lower() for r in rows}

    def purge(self, older_than_days: int, keep_per_session: int = MAX_TURNS_PER_SESSION) -> int:
        """Drop turns older than the TTL, and all but the newest ``keep_per_session`` turns of each workspace."""
        cutoff = time.time() - older_than_days * 86400
        n = self._exec("DELETE FROM turns WHERE created_at < ?", (cutoff,)).rowcount
        n += self._exec(
            """DELETE FROM turns WHERE id IN (
                   SELECT id FROM (
                       SELECT id, ROW_NUMBER() OVER (PARTITION BY session_id ORDER BY id DESC) AS rn FROM turns
                   ) AS ranked WHERE rn > ?
               )""",
            (keep_per_session,),
        ).rowcount
        return n

    # ---------------------------------------------------------------- pins
    def add_pin(self, session_id: str, title: str, question: str, plan: dict[str, Any], payload: dict[str, Any]) -> tuple[int, bool]:
        """Return (pin_id, created). Pinning the same question twice updates the existing pin."""
        existing = self._query("SELECT id FROM pins WHERE session_id = ? AND question = ?", (session_id, question))
        now = time.time()
        if existing:
            pid = existing[0]["id"]
            self._exec(
                "UPDATE pins SET title = ?, plan = ?, payload = ?, updated_at = ? WHERE id = ?",
                (title, json.dumps(plan), json.dumps(payload), now, pid),
            )
            return pid, False
        count = self._query("SELECT COUNT(*) AS n FROM pins WHERE session_id = ?", (session_id,))[0]["n"]
        if count >= MAX_PINS:
            raise ValueError(f"You can pin up to {MAX_PINS} answers. Remove one first.")
        rows = self._query(
            "INSERT INTO pins (session_id, created_at, updated_at, title, question, plan, payload) VALUES (?,?,?,?,?,?,?) RETURNING id",
            (session_id, now, now, title, question, json.dumps(plan), json.dumps(payload)),
        )
        return int(rows[0]["id"]), True

    def list_pins(self, session_id: str) -> list[dict[str, Any]]:
        rows = self._query("SELECT * FROM pins WHERE session_id = ? ORDER BY id DESC", (session_id,))
        for r in rows:
            r["plan"] = json.loads(r["plan"])
            r["payload"] = json.loads(r["payload"])
            r.pop("session_id", None)
        return rows

    def get_pin(self, session_id: str, pin_id: int) -> dict[str, Any] | None:
        rows = self._query("SELECT * FROM pins WHERE session_id = ? AND id = ?", (session_id, pin_id))
        if not rows:
            return None
        r = rows[0]
        r["plan"] = json.loads(r["plan"])
        r["payload"] = json.loads(r["payload"])
        return r

    def update_pin(self, session_id: str, pin_id: int, payload: dict[str, Any]) -> None:
        self._exec(
            "UPDATE pins SET payload = ?, updated_at = ? WHERE session_id = ? AND id = ?",
            (json.dumps(payload), time.time(), session_id, pin_id),
        )

    def delete_pin(self, session_id: str, pin_id: int) -> bool:
        return self._exec("DELETE FROM pins WHERE session_id = ? AND id = ?", (session_id, pin_id)).rowcount > 0

    def clear_pins(self, session_id: str) -> int:
        return self._exec("DELETE FROM pins WHERE session_id = ?", (session_id,)).rowcount


store = Store()
