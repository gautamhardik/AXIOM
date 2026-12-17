"""Pinned answers ("board"): save an answer, list, re-run against the database, delete."""

from __future__ import annotations

import asyncio
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from backend.api.deps import workspace_id
from backend.core.store import store
from backend.engine.parser import Plan, Slots
from backend.engine.present import present
from backend.tools.common import ToolError
from backend.tools.registry import TOOLS, run_tool

router = APIRouter()


class PinPlan(BaseModel):
    tool: str = Field(..., max_length=64)
    args: dict[str, Any] = Field(default_factory=dict)
    kind: Literal["kpi", "timeseries", "ranking", "distribution", "share", "relationship", "comparison", "metadata"] = "ranking"
    meta: dict[str, Any] = Field(default_factory=dict)
    slots: dict[str, Any] = Field(default_factory=dict)


class PinRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000)
    title: str = Field(..., min_length=1, max_length=200)
    plan: PinPlan


def normalise_plan(p: PinPlan) -> dict[str, Any]:
    """Validate a client-supplied plan and keep only well-formed, known fields."""
    tool = TOOLS.get(p.tool)
    if tool is None:
        raise HTTPException(status_code=422, detail="Unknown analysis in pin.")
    try:
        args = tool.normalise(p.args)
    except ToolError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    meta: dict[str, Any] = {}
    show = p.meta.get("show")
    if isinstance(show, list) and all(isinstance(x, str) and len(x) <= 40 for x in show[:6]):
        meta["show"] = show[:6]
    labels = p.meta.get("labels")
    if isinstance(labels, dict) and all(isinstance(labels.get(k), str) for k in ("a", "b")):
        meta["labels"] = {"a": labels["a"][:60], "b": labels["b"][:60]}
    slots: dict[str, Any] = {}
    for k, v in p.slots.items():
        if k not in Slots.__dataclass_fields__ or k == "notes":
            continue
        if isinstance(v, (str, int, float)) and not isinstance(v, bool) and len(str(v)) <= 120:
            slots[k] = v
        elif isinstance(v, list) and len(v) <= 25 and all(isinstance(x, str) and len(x) <= 80 for x in v):
            slots[k] = v
    return {"tool": p.tool, "args": args, "kind": p.kind, "meta": meta, "slots": slots}


def _plan(raw: dict[str, Any]) -> Plan:
    tool = raw.get("tool")
    if not isinstance(tool, str) or tool not in TOOLS:
        raise HTTPException(status_code=422, detail="Unknown analysis in pin.")
    slots = Slots(**{k: v for k, v in (raw.get("slots") or {}).items() if k in Slots.__dataclass_fields__ and k != "notes"})
    return Plan(tool, dict(raw.get("args") or {}), raw.get("kind") or "ranking", raw.get("title") or "", slots, meta=raw.get("meta") or {})


async def _compute(question: str, title: str, raw_plan: dict[str, Any]) -> dict[str, Any]:
    plan = _plan(raw_plan)
    plan.title = title
    try:
        result = await asyncio.to_thread(run_tool, plan.tool, plan.args)
    except ToolError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    try:
        pres = present(plan, result, question)
    except (KeyError, TypeError, ValueError, IndexError, AttributeError) as e:
        # A plan whose presentation kind does not fit its analysis (hand-made or outdated pin).
        raise HTTPException(status_code=422, detail="This pin does not describe a valid analysis.") from e
    return {
        "answer": pres.answer,
        "kpis": pres.kpis,
        "chart": pres.chart,
        "table": pres.table,
        "notes": pres.notes,
        "kind": plan.kind,
        "sql": result.sql,
    }


@router.get("")
def list_pins(ws: str = Depends(workspace_id)) -> dict[str, Any]:
    return {"pins": store.list_pins(ws)}


@router.post("", status_code=201)
async def create_pin(req: PinRequest, ws: str = Depends(workspace_id)) -> dict[str, Any]:
    plan = normalise_plan(req.plan)
    payload = await _compute(req.question, req.title, plan)
    try:
        pin_id, created = await asyncio.to_thread(store.add_pin, ws, req.title, req.question, plan, payload)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    return {"id": pin_id, "created": created}


@router.post("/{pin_id}/refresh")
async def refresh_pin(pin_id: int, ws: str = Depends(workspace_id)) -> dict[str, Any]:
    pin = await asyncio.to_thread(store.get_pin, ws, pin_id)
    if not pin:
        raise HTTPException(status_code=404, detail="Pin not found.")
    payload = await _compute(pin["question"], pin["title"], pin["plan"])
    changed = _diff(pin["payload"].get("table"), payload.get("table"))
    await asyncio.to_thread(store.update_pin, ws, pin_id, payload)
    return {"id": pin_id, "payload": payload, "changes": changed}


@router.delete("/{pin_id}", status_code=204)
def delete_pin(pin_id: int, ws: str = Depends(workspace_id)) -> None:
    if not store.delete_pin(ws, pin_id):
        raise HTTPException(status_code=404, detail="Pin not found.")


@router.delete("", status_code=204)
def clear_pins(ws: str = Depends(workspace_id)) -> None:
    store.clear_pins(ws)


def _diff(old: dict[str, Any] | None, new: dict[str, Any] | None, threshold: float = 0.05) -> list[dict[str, Any]]:
    """Rows whose first numeric value moved by at least ``threshold`` (relative, either direction)."""
    if not old or not new or not old.get("rows") or not new.get("rows"):
        return []
    cols = [c["key"] for c in new["columns"]]
    key = cols[0]
    num = next((c for c in cols[1:] if isinstance(new["rows"][0].get(c), (int, float))), None)
    if not num:
        return []
    before = {r.get(key): r.get(num) for r in old["rows"]}
    out = []
    for r in new["rows"]:
        a, b = before.get(r.get(key)), r.get(num)
        if isinstance(a, (int, float)) and isinstance(b, (int, float)) and a != b:
            rel = (b - a) / abs(a) if a else float("inf")
            if abs(rel) >= threshold:
                out.append({"key": r.get(key), "metric": num, "before": a, "after": b, "relative": round(rel, 4)})
    return out
