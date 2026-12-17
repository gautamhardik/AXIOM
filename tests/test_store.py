"""The app store behaves the same on SQLite and on Postgres.

Postgres runs only when TEST_DATABASE_URL is set; each run uses its own schema and drops it afterwards.
"""

from __future__ import annotations

import os
import uuid

import pytest

from backend.core.store import MAX_PINS, Store


def _pg_store():
    url = os.environ.get("TEST_DATABASE_URL", "")
    if not url:
        pytest.skip("TEST_DATABASE_URL not set")
    psycopg = pytest.importorskip("psycopg")
    schema = f"t_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(url, autocommit=True) as c:
        c.execute(f'CREATE SCHEMA "{schema}"')
    sep = "&" if "?" in url else "?"
    # Neon's pooled endpoint (PgBouncer) rejects startup options, so the per-test schema uses the direct host.
    direct = url.replace("-pooler.", ".")
    store = Store(url=f"{direct}{sep}options=-csearch_path%3D{schema}")
    return store, lambda: _drop(url, schema, store)


def _drop(url: str, schema: str, store: Store) -> None:
    import psycopg

    store._close()
    with psycopg.connect(url, autocommit=True) as c:
        c.execute(f'DROP SCHEMA "{schema}" CASCADE')


@pytest.fixture(params=["sqlite", "postgres"])
def store(request, tmp_path):
    if request.param == "sqlite":
        s = Store(path=tmp_path / "app.db", url="")
        yield s
        s._close()
    else:
        s, cleanup = _pg_store()
        try:
            yield s
        finally:
            cleanup()


def test_backend_name(store):
    assert store.backend in {"sqlite", "postgres"}
    assert store.ping()


def test_turns_round_trip(store):
    assert store.last_turn("ws", "c1") is None
    store.add_turn("ws", "c1", "Revenue in 2017", {"year": 2017}, "revenue_trend", {"year": 2017}, "R$ 5.96M")
    store.add_turn("ws", "c1", "hello", None, None, None, "hi")  # no slots: not a follow-up anchor
    store.add_turn("ws", "c2", "Other chat", {"year": 2018}, "t", {}, "x")
    last = store.last_turn("ws", "c1")
    assert last["question"] == "Revenue in 2017"
    assert last["slots"] == {"year": 2017} and last["args"] == {"year": 2017}
    assert [h["question"] for h in store.history("ws", "c1")] == ["Revenue in 2017", "hello"]
    assert store.asked("ws", "c1") == {"revenue in 2017", "hello"}
    assert store.last_turn("other", "c1") is None  # workspaces are separate


def test_purge(store):
    for i in range(5):
        store.add_turn("ws", "c", f"q{i}", {"i": i}, "t", {}, "a")
    assert store.purge(older_than_days=30, keep_per_session=2) == 3
    assert store.asked("ws", "c") == {"q3", "q4"}
    assert store.purge(older_than_days=-1) == 2


def test_pins(store):
    pid, created = store.add_pin("ws", "Revenue", "Revenue in 2017", {"tool": "t"}, {"rows": [1]})
    assert created and isinstance(pid, int)
    pid2, created2 = store.add_pin("ws", "Revenue v2", "Revenue in 2017", {"tool": "t"}, {"rows": [2]})
    assert (pid2, created2) == (pid, False)
    pins = store.list_pins("ws")
    assert len(pins) == 1 and pins[0]["title"] == "Revenue v2" and pins[0]["payload"] == {"rows": [2]}
    assert "session_id" not in pins[0]
    store.update_pin("ws", pid, {"rows": [3]})
    assert store.get_pin("ws", pid)["payload"] == {"rows": [3]}
    assert store.get_pin("other", pid) is None
    assert not store.delete_pin("other", pid)
    assert store.delete_pin("ws", pid)
    assert store.list_pins("ws") == []


def test_pin_limit_and_clear(store):
    for i in range(MAX_PINS):
        store.add_pin("ws", f"t{i}", f"q{i}", {}, {})
    with pytest.raises(ValueError):
        store.add_pin("ws", "one more", "q-extra", {}, {})
    assert store.clear_pins("ws") == MAX_PINS
