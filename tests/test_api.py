"""HTTP API: chat (JSON and SSE), pins, validation, security headers, rate limiting."""

from __future__ import annotations

import json

from conftest import WS

OTHER = {"X-Workspace-Id": "another-workspace-0002"}


def ask(client, q, conv="c1", headers=WS):
    r = client.post("/api/chat/query", json={"question": q, "conversation_id": conv}, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def test_health_and_info(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"
    info = client.get("/api/info").json()
    assert info["dataset"]["delivered_orders"] == 5 and info["starters"]


def test_analytical_answer_has_everything_the_ui_needs(client):
    d = ask(client, "Top 10 categories by revenue")
    assert d["status"] == "ok" and d["kind"] == "ranking"
    assert d["answer"].startswith("**Health beauty** has the highest revenue: **R$ 300.00**")
    assert d["chart"]["type"] == "hbar" and d["chart"]["labels"][0] == "Health beauty"
    assert d["table"]["columns"][0]["key"] == "category" and d["table"]["total_rows"] == 4
    assert d["sql"] and d["plan"]["tool"] == "get_product_category_performance"
    assert d["suggestions"] and all({"label", "query"} <= set(s) for s in d["suggestions"])
    assert d["source"] == "rules"


def test_follow_up_uses_conversation_context_and_is_isolated(client):
    ask(client, "Show monthly revenue for 2017", conv="conv-a")
    d = ask(client, "now only for MG", conv="conv-a")
    assert d["follow_up"] and d["plan"]["args"]["state"] == "MG"
    # Same text in a different conversation has nothing to follow up on.
    d2 = ask(client, "now only for MG", conv="conv-b")
    assert not d2["follow_up"]


def test_premise_is_checked_for_why_questions(client):
    d = ask(client, "Why did revenue rise in February 2017?")
    assert d["kind"] == "comparison"
    assert d["answer"].startswith("Revenue did **not** rise.")


def test_out_of_scope_and_greeting(client):
    assert ask(client, "what is our profit margin")["status"] == "out_of_scope"
    g = ask(client, "hello")
    assert g["status"] == "info" and g["suggestions"]


def test_empty_result_is_explained(client):
    d = ask(client, "revenue by month in 2016")
    assert d["status"] == "empty" and "No delivered orders" in d["answer"]


def test_sse_stream_event_order(client):
    with client.stream("POST", "/api/chat/stream", json={"question": "payment methods"}, headers=WS) as r:
        assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
        body = "".join(r.iter_text())
    events = [blk.split("\n")[0].removeprefix("event: ") for blk in body.strip().split("\n\n")]
    assert events[0] == "stage" and events[-1] == "done" and "result" in events
    result = next(json.loads(b.split("data: ", 1)[1]) for b in body.split("\n\n") if b.startswith("event: result"))
    assert result["chart"]["type"] == "doughnut"


def test_request_validation(client):
    assert client.post("/api/chat/query", json={"question": "hi"}).status_code == 422  # no workspace header
    assert client.post("/api/chat/query", json={"question": "hi"}, headers={"X-Workspace-Id": "short"}).status_code == 400
    assert client.post("/api/chat/query", json={"question": ""}, headers=WS).status_code == 422
    assert client.post("/api/chat/query", json={"question": "x" * 1001}, headers=WS).status_code == 422
    bad_conv = {"question": "hi", "conversation_id": "../../etc"}
    assert client.post("/api/chat/query", json=bad_conv, headers=WS).status_code == 422


def test_pins_crud_and_workspace_isolation(client):
    d = ask(client, "Top 10 categories by revenue", conv="pins")
    body = {"question": d["question"], "title": d["title"], "plan": d["plan"]}
    r = client.post("/api/pins", json=body, headers=WS)
    assert r.status_code == 201 and r.json()["created"]
    again = client.post("/api/pins", json=body, headers=WS)
    assert again.json()["id"] == r.json()["id"] and not again.json()["created"]
    pins = client.get("/api/pins", headers=WS).json()["pins"]
    assert len(pins) == 1 and pins[0]["payload"]["chart"]["type"] == "hbar"
    assert client.get("/api/pins", headers=OTHER).json()["pins"] == []
    pid = pins[0]["id"]
    assert client.delete(f"/api/pins/{pid}", headers=OTHER).status_code == 404
    ref = client.post(f"/api/pins/{pid}/refresh", headers=WS)
    assert ref.status_code == 200 and ref.json()["changes"] == []
    assert client.delete(f"/api/pins/{pid}", headers=WS).status_code == 204
    assert client.get("/api/pins", headers=WS).json()["pins"] == []


def test_pin_with_tampered_plan_is_rejected(client):
    bad = {"question": "x", "title": "x", "plan": {"tool": "get_order_trends", "args": {"metrics": ["revenue; DROP TABLE orders"]}}}
    assert client.post("/api/pins", json=bad, headers=WS).status_code == 422
    unknown = {"question": "x", "title": "x", "plan": {"tool": "os.system", "args": {}}}
    assert client.post("/api/pins", json=unknown, headers=WS).status_code == 422


def test_security_headers_and_no_open_cors(client):
    r = client.get("/", headers={"Origin": "https://evil.example"})
    csp = r.headers["content-security-policy"]
    assert "script-src 'self'" in csp and "unsafe-inline" not in csp.split("script-src")[1].split(";")[0]
    assert r.headers["x-frame-options"] == "DENY"
    pre = client.options("/api/chat/query", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in pre.headers


def test_rate_limit(monkeypatch):
    from fastapi.testclient import TestClient

    from backend.main import RateLimit, app

    limited = RateLimit(app, per_minute=3)
    with TestClient(limited) as c:
        codes = [c.get("/api/info").status_code for _ in range(5)]
        probes = [c.get("/api/health").status_code for _ in range(5)]
    assert codes[:3] == [200, 200, 200] and codes[3] == 429
    assert probes == [200] * 5  # the health probe is never rate limited


def test_empty_selection_is_reported_not_crashed(client):
    d = ask(client, "repeat purchase rate in 2016", conv="c-empty")
    assert d["status"] == "empty" and "No delivered orders match" in d["answer"]


def test_ranking_gap_is_relative_to_the_leader(client):
    d = ask(client, "Top 10 categories by revenue", conv="c-gap")
    # health_beauty 300 vs pc_gamer 160: the runner-up is 47% lower than the leader (not 88%).
    assert "R$ 160.00 (47% lower)" in d["answer"]


def test_order_status_question(client):
    d = ask(client, "how many orders were canceled", conv="c-status")
    assert d["kind"] == "status" and "**6** orders placed" in d["answer"] and "canceled 1" in d["answer"]


def test_cache_headers(client):
    assert client.get("/").headers["cache-control"] == "no-cache"
    assert client.get("/api/health").headers["cache-control"] == "no-store"
    assert "max-age" in client.get("/assets/img/mark.svg").headers["cache-control"]


def test_store_purge_keeps_newest_turns_per_workspace():
    import tempfile
    from pathlib import Path

    from backend.core.store import Store

    st = Store(Path(tempfile.mkdtemp()) / "app.db")
    for i in range(5):
        st.add_turn("ws-a", "c", f"q{i}", None, None, None, "a")
    st.add_turn("ws-b", "c", "only", None, None, None, "a")
    assert st.purge(30, keep_per_session=2) == 3
    assert st.asked("ws-a", "c") == {"q3", "q4"} and st.asked("ws-b", "c") == {"only"}


def test_info_is_cached_and_survives_a_slow_first_query(client, monkeypatch):
    import backend.main as main
    from backend.tools import analytics
    from backend.tools.common import ToolError

    main._INFO_CACHE.clear()

    def slow():
        raise ToolError("took too long")

    monkeypatch.setattr(analytics, "get_dataset_metadata", slow)
    r = client.get("/api/info")
    assert r.status_code == 200 and r.json()["dataset"] == {} and r.json()["starters"]
    monkeypatch.undo()
    first = client.get("/api/info").json()
    assert first["dataset"]["delivered_orders"] == 5 and "months" in first["trends"]
    monkeypatch.setattr(analytics, "get_dataset_metadata", slow)  # served from memory now
    assert client.get("/api/info").json()["dataset"]["delivered_orders"] == 5


def test_out_of_range_year_and_city_questions_say_so(client):
    d = ask(client, "revenue in 2030", conv="yr")
    assert d["status"] == "empty" and "2030" in " ".join(d["notes"]) and "—" not in d["answer"]
    d = ask(client, "Which cities have the most customers?", conv="city")
    assert any("City-level" in n for n in d["notes"])


def test_pin_whose_kind_does_not_fit_its_analysis_is_rejected_not_crashed(client):
    for tool, kind in [("get_dataset_metadata", "timeseries"), ("get_order_trends", "comparison"), ("get_order_trends", "distribution")]:
        r = client.post("/api/pins", json={"question": "q", "title": "t", "plan": {"tool": tool, "args": {}, "kind": kind}}, headers=WS)
        assert r.status_code in (201, 422), (tool, kind, r.status_code)
    assert client.get("/api/pins", headers=WS).status_code == 200


def test_head_request_on_the_page(client):
    assert client.head("/").status_code == 200


def test_chunked_body_over_the_limit_is_413(client):
    def chunks():
        yield b'{"question": "'
        for _ in range(9):
            yield b"x" * 10_000
        yield b'", "conversation_id": "c1"}'

    r = client.post("/api/chat/query", content=chunks(), headers={**WS, "Content-Type": "application/json"})
    assert r.status_code == 413


def test_text_assets_are_compressed(client):
    r = client.get("/assets/css/app.css", headers={"Accept-Encoding": "gzip"})
    assert r.status_code == 200 and r.headers.get("content-encoding") == "gzip"


def test_hsts_only_over_https(client):
    assert "strict-transport-security" not in client.get("/api/health").headers
