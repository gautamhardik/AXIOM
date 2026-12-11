"""Optional LLM tier, exercised against a mocked OpenAI-compatible server."""

from __future__ import annotations

import json

import httpx
import pytest

from backend.core.config import LLMProvider
from backend.llm.client import LLMClient, LLMUnavailable
from backend.llm.prompts import ungrounded_numbers

P1 = LLMProvider(name="one", base_url="https://one.test/v1", api_key="k1", model="m1")
P2 = LLMProvider(name="two", base_url="https://two.test/v1", api_key="k2", model="m2")


def transport(handler):
    return httpx.MockTransport(handler)


def chat_response(message):
    return httpx.Response(200, json={"choices": [{"message": message}]})


async def test_failover_to_next_provider_and_cooldown():
    calls = []

    def handler(req):
        calls.append(req.url.host)
        if req.url.host == "one.test":
            return httpx.Response(503)
        return chat_response({"content": "ok"})

    c = LLMClient([P1, P2], transport(handler))
    assert (await c.complete([{"role": "user", "content": "x"}]))["content"] == "ok"
    assert c.last_provider == "two"
    await c.complete([{"role": "user", "content": "x"}])
    assert calls == ["one.test", "two.test", "two.test"]  # provider one is cooling down


async def test_all_providers_down_raises():
    c = LLMClient([P1], transport(lambda req: httpx.Response(500)))
    with pytest.raises(LLMUnavailable):
        await c.complete([{"role": "user", "content": "x"}])


async def test_stream_parses_sse_deltas():
    chunks = [{"choices": [{"delta": {"content": t}}]} for t in ["Hel", "lo"]]
    body = "".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n"
    c = LLMClient([P1], transport(lambda req: httpx.Response(200, text=body)))
    assert "".join([d async for d in c.stream([{"role": "user", "content": "x"}])]) == "Hello"


def test_grounding_check():
    sources = [{"revenue": 1233131.72, "share": 9.33, "orders": 8647}]
    assert ungrounded_numbers("Health beauty earned R$ 1.23M (9.3%) from 8,647 orders in 2017; top 3.", sources) == []
    assert ungrounded_numbers("Revenue was R$ 1,233,131.72.", sources) == []
    assert ungrounded_numbers("Revenue will reach R$ 2.5M next year.", sources) == ["R$ 2.5M"]
    assert ungrounded_numbers("About 42% of buyers are repeat customers.", sources) == ["42%"]


async def test_pipeline_uses_llm_for_unmapped_question_and_rejects_invented_numbers(monkeypatch):
    from backend.engine import pipeline

    def handler(req):
        body = json.loads(req.content)
        if body.get("stream"):
            text = "Health beauty leads with R$ 999.99 in revenue."  # invented number -> must be replaced
            return httpx.Response(200, text=f"data: {json.dumps({'choices': [{'delta': {'content': text}}]})}\n\ndata: [DONE]\n\n")
        call = {"function": {"name": "get_product_category_performance", "arguments": json.dumps({"sort_by": "revenue", "limit": 3})}}
        return chat_response({"tool_calls": [call]})

    monkeypatch.setattr(pipeline, "llm", LLMClient([P1], transport(handler)))
    events = [e async for e in pipeline.answer_events("which merch lines bring in the most cash", "ws-llm-test-0000001", "c")]
    names = [e["event"] for e in events]
    result = next(e["data"] for e in events if e["event"] == "result")
    assert result["plan"]["tool"] == "get_product_category_performance" and result["source"] == "llm:one"
    # Narration is buffered and checked before display, so the invented number never reaches the client.
    assert "replace" not in names
    assert not any("999.99" in e["data"].get("text", "") for e in events if e["event"] == "delta")
    done = events[-1]["data"]
    assert "999.99" not in done["answer"] and done["answer"].startswith("**Health beauty**")


async def test_pipeline_keeps_grounded_llm_narrative(monkeypatch):
    from backend.engine import pipeline

    text = "Health beauty leads with **R$ 300.00**, ahead of pc gamer at R$ 160.00."

    def handler(req):
        return httpx.Response(200, text=f"data: {json.dumps({'choices': [{'delta': {'content': text}}]})}\n\ndata: [DONE]\n\n")

    monkeypatch.setattr(pipeline, "llm", LLMClient([P1], transport(handler)))
    events = [e async for e in pipeline.answer_events("Top 10 categories by revenue", "ws-llm-test-0000002", "c")]
    assert events[-1]["data"]["answer"] == text
    assert events[-1]["data"]["source"] == "llm:one"
