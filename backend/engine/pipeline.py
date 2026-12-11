"""Question -> events. Shared by the streaming and the JSON endpoints.

Flow: parse (rules) -> [LLM plan if the rules can't map it] -> run tool ->
present (deterministic narrative, KPIs, chart, table) -> [LLM narrative, kept
only if every number in it appears in the results] -> suggestions -> save turn.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
import uuid
from collections.abc import AsyncIterator
from typing import Any

from backend.core.config import settings
from backend.core.store import store
from backend.engine import parser
from backend.engine.fmt import pretty_category
from backend.engine.parser import Parsed, Plan, Slots
from backend.engine.present import Presentation, present
from backend.engine.suggestions import STARTERS, suggest
from backend.llm.client import llm
from backend.llm.prompts import PLANNER_SYSTEM, narrator_messages, ungrounded_numbers
from backend.tools.common import ToolError
from backend.tools.registry import TOOLS, llm_tool_schemas, run_tool

logger = logging.getLogger(__name__)

Event = dict[str, Any]

GREETING = (
    "Hi! I'm AXIOM. Ask me anything about the Olist marketplace data: revenue and order trends, product "
    "categories, sellers, delivery performance, reviews, payments or repeat customers. Every answer comes with "
    "the numbers, a chart and the exact query I ran."
)
HELP = (
    "I answer questions about the Olist Brazilian e-commerce dataset (about 96k delivered orders, Sep 2016 to Aug 2018). "
    "For example:\n\n"
    "- **Trends:** *monthly revenue in 2017*, *orders by day of week*\n"
    "- **Rankings:** *top 10 categories by revenue in RJ*, *fastest sellers*\n"
    "- **Delivery:** *which states have the worst on-time delivery?*\n"
    "- **Customers:** *repeat purchase rate*, *review score distribution for electronics*\n"
    "- **Why questions:** *why did revenue rise in November 2017?*\n"
    "- **Relationships:** *do sellers with faster delivery get better reviews?*\n\n"
    "Follow-ups work too: *now only for SP*, *what about 2018?*, *by quarter instead*."
)
THANKS = "You're welcome. Ask another question whenever you're ready."
UNKNOWN = (
    "I couldn't map that to the data. I can analyse orders, revenue, categories, sellers, customers, states, "
    "payments, reviews and delivery for Olist orders from Sep 2016 to Aug 2018. Try one of the suggestions below."
)


def _event(name: str, data: Any) -> Event:
    return {"event": name, "data": data}


def _chips(slots: Slots | None, plan: Plan | None) -> list[str]:
    if not slots:
        return []
    chips = []
    if slots.period_label:
        chips.append(slots.period_label)
    elif plan and plan.tool not in {"compare_periods", "get_dataset_metadata"}:
        chips.append("All dates")
    if slots.state:
        chips.append(f"Customers in {slots.state}")
    if slots.states:
        chips.append(slots.region_label or f"Customers in {', '.join(slots.states)}")
    if slots.seller_state:
        chips.append(f"Sellers in {slots.seller_state}")
    if slots.category_label:
        chips.append(slots.category_label.title())
    elif slots.categories:
        chips.append(", ".join(pretty_category(c) for c in slots.categories[:3]))
    if plan and plan.args.get("min_orders", 1) > 1:
        chips.append(f"≥ {plan.args['min_orders']} orders")
    return chips


def _base(question: str, status: str, answer: str | None, **extra: Any) -> dict[str, Any]:
    return {
        "id": uuid.uuid4().hex,
        "status": status,
        "question": question,
        "title": extra.pop("title", None),
        "kind": extra.pop("kind", None),
        "answer": answer,
        "kpis": [],
        "chart": None,
        "table": None,
        "notes": [],
        "filters": [],
        "suggestions": [],
        "plan": None,
        "sql": None,
        "definitions": {},
        "source": "rules",
        "follow_up": False,
        **extra,
    }


# ----------------------------------------------------------------- LLM planning

KIND_BY_TOOL = {
    "get_product_category_performance": "ranking",
    "get_seller_performance": "ranking",
    "get_state_performance": "ranking",
    "analyze_relationship": "relationship",
    "compare_periods": "comparison",
    "get_dataset_metadata": "metadata",
    "get_order_status": "status",
}


def plan_from_tool_call(name: str, args: Any) -> Plan:
    """Turn an LLM tool call into a Plan. Arguments are shape-checked by the tool registry."""
    tool = TOOLS[name]
    args = tool.normalise(args)
    kind = KIND_BY_TOOL.get(name)
    meta: dict[str, Any] = {}
    if name == "get_delivery_performance" and args.get("group_by") in {"month", "quarter", "year", "none"}:
        # Delivery over time is a time series of delivery metrics.
        name, args = (
            "get_order_trends",
            {**_filter_args(args), "metrics": ["on_time_rate", "avg_delivery_days"], "group_by": args["group_by"]},
        )
    elif name == "get_customer_review_analysis" and args.get("group_by", "overall") in {"overall", "month", "quarter"}:
        g = args.get("group_by", "overall")
        name, args = (
            "get_order_trends",
            {
                **_filter_args(args),
                "metrics": ["avg_review", "reviews", "positive_share", "negative_share"][: 4 if g == "overall" else 1],
                "group_by": "none" if g == "overall" else g,
            },
        )
    if name == "get_order_trends":
        metrics = [m for m in (args.get("metrics") or ["revenue"]) if isinstance(m, str)] or ["revenue"]
        group = args.get("group_by", "month")
        kind = "kpi" if group == "none" else "timeseries"
        if kind == "timeseries":
            meta = {"show": [m for m in metrics if m != "orders"][:2] or ["orders"]}
            metrics = list(dict.fromkeys(metrics + ["orders"]))
        args = {**args, "metrics": metrics, "group_by": group}
    elif name == "get_customer_review_analysis":
        kind = "distribution" if args.get("group_by") == "score" else "ranking"
    elif name == "get_payment_breakdown":
        kind = "ranking" if args.get("group_by") == "installments" else "share"
    elif name == "get_delivery_performance":
        kind = "ranking"
    elif name == "get_customer_retention":
        g = args.get("group_by", "none")
        kind = "kpi" if g == "none" else "timeseries" if g == "cohort_month" else "ranking"
    elif name == "compare_periods":
        meta = {"labels": {"a": f"{args.get('a_from')} – {args.get('a_to')}", "b": f"{args.get('b_from')} – {args.get('b_to')}"}}
    frm, to = args.get("from_date"), args.get("to_date")
    slots = Slots(
        from_date=frm,
        to_date=to,
        state=args.get("state"),
        seller_state=args.get("seller_state"),
        states=[str(x).upper() for x in (args.get("states") or [])],
        categories=list(args.get("categories") or []),
        period_label=(f"{frm or 'start'} to {to or 'end'}" if (frm or to) else None),
        metric=(args.get("metrics") or [None])[0] or args.get("sort_by"),
        rel_x=args.get("x"),
        rel_y=args.get("y"),
        level=args.get("level"),
    )
    title = tool.description.split(".")[0]
    return Plan(name, args, kind or "ranking", title, slots, [], source="llm", meta=meta)


def _filter_args(args: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in args.items() if k in {"from_date", "to_date", "state", "states", "seller_state", "categories"}}


async def llm_plan(question: str, history: list[dict[str, Any]]) -> tuple[Plan | None, str | None]:
    messages: list[dict[str, Any]] = [{"role": "system", "content": PLANNER_SYSTEM}]
    for turn in history[-4:]:
        messages.append({"role": "user", "content": str(turn.get("question", ""))[:500]})
        if turn.get("answer"):
            messages.append({"role": "assistant", "content": str(turn["answer"])[:400]})
    messages.append({"role": "user", "content": question})
    async with asyncio.timeout(settings.LLM_TIMEOUT_SECONDS + 5):
        msg = await llm.complete(messages, tools=llm_tool_schemas())
    calls = msg.get("tool_calls")
    if isinstance(calls, list) and calls and isinstance(calls[0], dict):
        fn = calls[0].get("function") if isinstance(calls[0].get("function"), dict) else {}
        name = str(fn.get("name") or "").strip()
        raw = fn.get("arguments") or "{}"
        try:
            args = json.loads(raw) if isinstance(raw, str) else raw
        except ValueError:
            args = {}
        if name in TOOLS and isinstance(args, dict):
            return plan_from_tool_call(name, args), None
    text = _clean(str(msg.get("content") or ""))[:800]
    # Free-text replies are only used to explain scope; they must not carry figures.
    if text and ungrounded_numbers(text, []):
        return None, None
    return None, text or None


def _clean(text: str) -> str:
    return re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()


def _starters(asked: set[str], n: int = 4) -> list[dict[str, str]]:
    return [s for s in STARTERS if s["query"].lower() not in asked][:n]


# ----------------------------------------------------------------- main entry


async def answer_events(question: str, session_id: str, conversation_id: str) -> AsyncIterator[Event]:
    t0 = time.perf_counter()
    question = question.strip()
    elapsed = lambda: round((time.perf_counter() - t0) * 1000)  # noqa: E731
    last = await asyncio.to_thread(store.last_turn, session_id, conversation_id)
    previous = Slots(**{k: v for k, v in last["slots"].items() if k in Slots.__dataclass_fields__}) if last and last.get("slots") else None
    asked = await asyncio.to_thread(store.asked, session_id, conversation_id)

    async def save(slots: dict[str, Any] | None, tool: str | None, args: dict[str, Any] | None, answer: str) -> None:
        await asyncio.to_thread(store.add_turn, session_id, conversation_id, question, slots, tool, args, answer)

    yield _event("stage", {"label": "Understanding the question"})
    parsed: Parsed = parser.parse(question, previous)
    plan = parsed.plan
    source = "rules"

    if parsed.kind in {"greeting", "thanks", "help", "out_of_scope", "info"} or (parsed.kind == "unknown" and not llm.enabled):
        text = {"greeting": GREETING, "thanks": THANKS, "help": HELP}.get(parsed.kind) or parsed.message or UNKNOWN
        status = {"out_of_scope": "out_of_scope", "unknown": "unknown"}.get(parsed.kind, "info")
        await save(None, None, None, text)
        yield _event("result", _base(question, status, text, suggestions=_starters(asked)))
        yield _event("done", {"answer": text, "elapsed_ms": elapsed()})
        return

    if parsed.kind == "unknown":
        yield _event("stage", {"label": "Planning with the language model"})
        text = None
        try:
            plan, text = await llm_plan(question, await asyncio.to_thread(store.history, session_id, conversation_id))
            source = f"llm:{llm.last_provider}"
        except Exception as e:  # noqa: BLE001 - any planner failure falls back to the offline reply
            logger.info("LLM planning failed: %s: %s", type(e).__name__, e)
            plan = None
        if plan is None:
            text = text or UNKNOWN
            await save(None, None, None, text)
            yield _event(
                "result",
                _base(
                    question,
                    "info" if text != UNKNOWN else "unknown",
                    text,
                    source=source if text != UNKNOWN else "rules",
                    suggestions=_starters(asked),
                ),
            )
            yield _event("done", {"answer": text, "elapsed_ms": elapsed()})
            return

    assert plan is not None
    yield _event("stage", {"label": f"Running {plan.tool.replace('_', ' ')}"})
    try:
        result = await asyncio.to_thread(run_tool, plan.tool, plan.args)
    except ToolError as e:
        text = f"I couldn't run that analysis: {e}"
        yield _event("result", _base(question, "error", text, suggestions=_starters(asked, 3)))
        yield _event("done", {"answer": text, "elapsed_ms": elapsed()})
        return

    yield _event("stage", {"label": "Writing the answer"})
    pres: Presentation = present(plan, result, question)
    suggestions = suggest(plan, pres.facts, result.rows, asked | {question.lower()})
    has_data = bool(result.rows) and not pres.empty
    narrate = llm.enabled and has_data and plan.kind != "metadata"
    payload = _base(
        question,
        "ok" if has_data else "empty",
        None if narrate else pres.answer,
        title=plan.title,
        kind=plan.kind,
        kpis=pres.kpis,
        chart=pres.chart,
        table=pres.table,
        notes=pres.notes,
        filters=_chips(plan.slots, plan),
        suggestions=suggestions,
        plan={"tool": plan.tool, "args": plan.args, "kind": plan.kind, "meta": plan.meta, "slots": plan.slots.to_dict()},
        sql=result.sql,
        definitions=result.definitions,
        source=source,
        follow_up=parsed.is_follow_up,
        timing={"query_ms": round(result.elapsed_ms)},
        narrating=narrate,
    )
    yield _event("result", payload)

    final = pres.answer
    if narrate:
        # The LLM text is buffered and checked before anything is shown: every number in it
        # must appear in the computed results, otherwise the deterministic answer is used.
        try:
            msgs = narrator_messages(question, plan.title, pres.facts, result.rows[:12], pres.answer, pres.notes)
            chunks: list[str] = []
            async with asyncio.timeout(20):
                async for delta in llm.stream(msgs):
                    chunks.append(delta)
            text = _clean("".join(chunks))
            bad = ungrounded_numbers(text, [result.rows, pres.facts, pres.kpis, pres.answer, result.summary])
            if text and not bad:
                final = text
                source = f"llm:{llm.last_provider}"
            else:
                logger.warning("LLM narrative rejected; ungrounded numbers: %s", bad[:5])
        except Exception as e:  # noqa: BLE001 - narration is optional
            logger.info("LLM narration unavailable: %s: %s", type(e).__name__, e)
        for piece in re.findall(r"\S+\s*", final):
            yield _event("delta", {"text": piece})

    await save(plan.slots.to_dict(), plan.tool, plan.args, final)
    yield _event("done", {"answer": final, "source": source, "elapsed_ms": elapsed()})


async def answer_json(question: str, session_id: str, conversation_id: str) -> dict[str, Any]:
    payload: dict[str, Any] = {}
    async for ev in answer_events(question, session_id, conversation_id):
        if ev["event"] == "result":
            payload = ev["data"]
        elif ev["event"] == "done":
            payload["answer"] = ev["data"]["answer"]
            payload["source"] = ev["data"].get("source", payload.get("source"))
            payload["elapsed_ms"] = ev["data"]["elapsed_ms"]
            payload.pop("narrating", None)
    return payload
