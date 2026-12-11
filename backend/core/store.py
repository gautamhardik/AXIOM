"""Application state in ``data/app.db``: conversation turns and pinned answers.

Both are keyed by a client-generated workspace id (a random UUID kept in the
browser). There are no user accounts; the id only separates browsers.
"""

from __future__ import annotations

import json
import sqlite3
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

MAX_PINS = 50
MAX_TURNS_PER_SESSION = 2000


class Store:
    def __init__(self, path: Path | None = None):
        self.path = Path(path or settings.app_db_path)
        self._lock = threading.Lock()
        self._conn: sqlite3.Connection | None = None

    @property
    def conn(self) -> sqlite3.Connection:
        if self._conn is None:
            self._conn = connect_readwrite(self.path)
            self._conn.executescript(SCHEMA)
        return self._conn

    def _exec(self, sql: str, params: tuple[Any, ...] = ()) -> sqlite3.Cursor:
        with self._lock:
            cur = self.conn.execute(sql, params)
            self.conn.commit()
            return cur

    def _query(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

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
                   ) WHERE rn > ?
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
        cur = self._exec(
            "INSERT INTO pins (session_id, created_at, updated_at, title, question, plan, payload) VALUES (?,?,?,?,?,?,?)",
            (session_id, now, now, title, question, json.dumps(plan), json.dumps(payload)),
        )
        return int(cur.lastrowid), True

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
