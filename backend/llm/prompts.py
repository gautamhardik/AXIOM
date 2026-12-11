"""Prompts and output checks for the optional LLM tier."""

from __future__ import annotations

import json
import math
import re
from collections.abc import Iterable
from typing import Any

PLANNER_SYSTEM = """You are the query planner for AXIOM, an analytics assistant over the public Olist Brazilian \
e-commerce dataset (delivered orders from Sep 2016 to Aug 2018, amounts in Brazilian reais, R$).

Your only job is to choose ONE tool call that answers the user's question. Rules:
- Always call a tool when the question can be answered from orders, revenue, products/categories, sellers, \
customers, states, payments, reviews or delivery.
- Revenue means item prices of delivered orders, excluding freight. Dates are inclusive YYYY-MM-DD purchase dates.
- Category names are English snake_case (e.g. health_beauty, bed_bath_table, computers_accessories).
- State codes are two-letter Brazilian codes (SP, RJ, MG...). "state" filters customers; "seller_state" filters sellers.
- If the question is outside the dataset (profit, marketing, demographics, forecasts, general knowledge), do NOT call \
a tool; reply in one or two sentences saying what the dataset can't answer and one related thing it can.
- Never invent numbers."""

NARRATOR_SYSTEM = """You write the answer text for AXIOM, an analytics assistant over the Olist Brazilian \
e-commerce dataset. You receive the user's question, the analysis that was run and its computed results.

Write a concise, plain-English answer for a business reader:
- Lead with the direct answer in one or two sentences, then up to three short bullet points with supporting facts.
- Use ONLY numbers that appear in the provided results, formatted as given (R$ for money, % for rates). \
Do not compute new figures, do not estimate, do not round differently.
- Mention the caveats provided if they matter. Never claim causation from correlations.
- No headings, no greetings, no recommendations that the data cannot support. Under 120 words. Markdown bold is allowed."""


NUM_RE = re.compile(r"(?<![\w.])[-+]?R?\$?\s?\d[\d,]*(?:\.\d+)?\s?(?:%|[KMB]\b|k\b|bn\b|million|billion|thousand)?", re.I)


DATE_IN_TEXT = re.compile(r"\b\d{4}-\d{2}(?:-\d{2})?(?:[ T]\d{2}:\d{2}(?::\d{2})?)?\b|\b\d{4}-Q[1-4]\b")
ID_IN_TEXT = re.compile(r"\b[0-9a-f]{32}\b")
DATASET_YEARS = {2016.0, 2017.0, 2018.0}


def _numbers_in(obj: Any) -> Iterable[float]:
    if isinstance(obj, bool):
        return
    if isinstance(obj, (int, float)):
        if not (isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj))):
            yield float(obj)
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _numbers_in(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from _numbers_in(v)
    elif isinstance(obj, str):
        # Dates and ids are not quantities: drop them so their digits don't widen the accepted set.
        text = ID_IN_TEXT.sub(" ", DATE_IN_TEXT.sub(" ", obj))
        for m in NUM_RE.finditer(text):
            v = parse_number(m.group(0))
            if v is not None:
                yield v


def parse_number(tok: str) -> float | None:
    t = tok.strip().lower().replace("r$", "").replace("$", "").strip()
    mult = 1.0
    for suffix, m in (("billion", 1e9), ("million", 1e6), ("thousand", 1e3), ("bn", 1e9), ("b", 1e9), ("m", 1e6), ("k", 1e3)):
        if t.endswith(suffix):
            mult, t = m, t[: -len(suffix)].strip()
            break
    t = t.rstrip("%").replace(",", "").strip()
    try:
        return float(t) * mult
    except ValueError:
        return None


def ungrounded_numbers(text: str, sources: Iterable[Any]) -> list[str]:
    """Numbers in ``text`` that do not match any number in ``sources`` (allowing display rounding)."""
    known = set()
    for s in sources:
        for v in _numbers_in(s):
            known.add(v)
    bad = []
    text = DATE_IN_TEXT.sub(" ", text)
    for m in NUM_RE.finditer(text):
        tok = m.group(0).strip()
        v = parse_number(tok)
        if v is None:
            continue
        if v in DATASET_YEARS and "%" not in tok and "$" not in tok:  # years of the dataset
            continue
        if v.is_integer() and 0 <= v <= 5 and "%" not in tok and "$" not in tok:  # "top 3", "5-star"
            continue
        if not any(_close(v, k) for k in known):
            bad.append(tok)
    return bad


def _close(v: float, k: float) -> bool:
    for cand in (k, abs(k), -k):
        if cand == 0:
            if v == 0:
                return True
            continue
        if abs(v - cand) / abs(cand) <= 0.006:
            return True
        if abs(v - cand) <= 0.051 and abs(cand) < 100:  # 1-decimal rounding of rates and scores
            return True
    return False


def narrator_messages(
    question: str, title: str, facts: dict[str, Any], table_preview: list[dict[str, Any]], draft: str, notes: list[str]
) -> list[dict[str, str]]:
    payload = {
        "analysis": title,
        "key_facts": facts,
        "rows_preview": table_preview,
        "caveats": notes,
        "reference_answer": draft,
    }
    return [
        {"role": "system", "content": NARRATOR_SYSTEM},
        {"role": "user", "content": f"Question: {question}\n\nResults (JSON):\n{json.dumps(payload, default=str)[:6000]}"},
    ]
