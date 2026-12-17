"""Shared building blocks for the analytics tools.

All tools read the derived tables ``fact_orders`` (one row per order) and
``fact_items`` (one row per item), built by ``backend.db.loader``.

Conventions used everywhere:
- Revenue = SUM(item price) of delivered orders. Freight is reported separately.
- Dates filter on the purchase date and are inclusive: ``to_date=2017-12-31`` includes the whole day.
- "On time" = delivered on or before the estimated delivery date (compared by calendar day).
"""

from __future__ import annotations

import json
import math
import os
import re
import sqlite3
import threading
import time
from collections import OrderedDict
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from backend.core.config import settings
from backend.db.connection import analytics_connection

VALID_STATES = frozenset("AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO".split())

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class ToolError(ValueError):
    """Invalid tool arguments. The message is safe to show to users."""


@dataclass
class ToolResult:
    rows: list[dict[str, Any]]
    sql: str
    params: list[Any] = field(default_factory=list)
    definitions: dict[str, str] = field(default_factory=dict)
    summary: dict[str, Any] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    elapsed_ms: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return clean(
            {
                "rows": self.rows,
                "row_count": len(self.rows),
                "sql": self.sql,
                "params": self.params,
                "definitions": self.definitions,
                "summary": self.summary,
                "notes": self.notes,
                "elapsed_ms": round(self.elapsed_ms, 1),
            }
        )


# ---------------------------------------------------------------- validation


def as_int(value: Any, name: str, default: int, lo: int, hi: int) -> int:
    if value is None or value == "":
        return default
    try:
        n = int(value)
    except (TypeError, ValueError, OverflowError):
        raise ToolError(f"`{name}` must be a whole number.") from None
    return max(lo, min(hi, n))


def as_choice(value: Any, name: str, choices: Iterable[str], default: str) -> str:
    if value is None or value == "":
        return default
    v = str(value).strip().lower()
    allowed = list(choices)
    if v not in allowed:
        raise ToolError(f"`{name}` must be one of: {', '.join(allowed)}.")
    return v


def as_state(value: Any, name: str = "state") -> str | None:
    if value in (None, ""):
        return None
    v = str(value).strip().upper()
    if v not in VALID_STATES:
        raise ToolError(f"`{name}` must be a two-letter Brazilian state code (e.g. SP, RJ).")
    return v


def as_date(value: Any, name: str) -> str | None:
    if value in (None, ""):
        return None
    v = str(value).strip()
    if len(v) == 19 and v[10] == " ":
        v = v[:10]
    if not DATE_RE.fullmatch(v) or not v.isascii():
        raise ToolError(f"`{name}` must be a date in YYYY-MM-DD format.")
    try:
        time.strptime(v, "%Y-%m-%d")
    except ValueError:
        raise ToolError(f"`{name}` is not a valid calendar date.") from None
    return v


def as_str_list(value: Any, name: str, max_len: int = 25) -> list[str]:
    if value in (None, "", []):
        return []
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, (list, tuple)):
        raise ToolError(f"`{name}` must be a list of strings.")
    if not all(isinstance(v, (str, int, float)) for v in value):
        raise ToolError(f"`{name}` must be a list of strings.")
    out = [str(v).strip().lower().replace(" ", "_")[:80] for v in value if str(v).strip()]
    if len(out) > max_len:
        raise ToolError(f"`{name}` accepts at most {max_len} values.")
    return out


@dataclass
class Filters:
    from_date: str | None = None
    to_date: str | None = None
    state: str | None = None  # customer state
    seller_state: str | None = None
    categories: list[str] = field(default_factory=list)
    states: list[str] = field(default_factory=list)  # several customer states (e.g. a region)
    exclude_categories: list[str] = field(default_factory=list)

    @classmethod
    def from_args(cls, args: dict[str, Any], allow: Iterable[str] = ("from_date", "to_date", "state", "categories")) -> Filters:
        allow = set(allow)
        f = cls(
            from_date=as_date(args.get("from_date"), "from_date") if "from_date" in allow else None,
            to_date=as_date(args.get("to_date"), "to_date") if "to_date" in allow else None,
            state=as_state(args.get("state")) if "state" in allow else None,
            seller_state=as_state(args.get("seller_state"), "seller_state") if "seller_state" in allow else None,
            categories=as_str_list(args.get("categories"), "categories") if "categories" in allow else [],
            exclude_categories=as_str_list(args.get("exclude_categories"), "exclude_categories") if "categories" in allow else [],
        )
        if "state" in allow and args.get("states"):
            codes = [as_state(s, "states") for s in as_str_list(args.get("states"), "states", 27)]
            codes = list(dict.fromkeys(c for c in codes if c))
            if len(codes) == 1:
                f.state = codes[0]
            elif codes:
                f.states, f.state = codes, None
        if f.from_date and f.to_date and f.from_date > f.to_date:
            raise ToolError("`from_date` must be on or before `to_date`.")
        return f

    def order_clauses(self, alias: str = "o") -> tuple[list[str], list[Any]]:
        """WHERE clauses on fact_orders. Category / seller filters use EXISTS on fact_items."""
        clauses: list[str] = []
        params: list[Any] = []
        if self.from_date:
            clauses.append(f"{alias}.purchase_date >= ?")
            params.append(self.from_date)
        if self.to_date:
            clauses.append(f"{alias}.purchase_date <= ?")
            params.append(self.to_date)
        if self.state:
            clauses.append(f"{alias}.customer_state = ?")
            params.append(self.state)
        if self.states:
            clauses.append(f"{alias}.customer_state IN ({','.join('?' * len(self.states))})")
            params.extend(self.states)
        item_conds, item_params = self.item_clauses("fi")
        if item_conds:
            clauses.append(f"EXISTS (SELECT 1 FROM fact_items fi WHERE fi.order_id = {alias}.order_id AND {' AND '.join(item_conds)})")
            params.extend(item_params)
        return clauses, params

    def item_clauses(self, alias: str = "i") -> tuple[list[str], list[Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if self.categories:
            clauses.append(f"{alias}.category IN ({','.join('?' * len(self.categories))})")
            params.extend(self.categories)
        if self.exclude_categories:
            clauses.append(f"{alias}.category NOT IN ({','.join('?' * len(self.exclude_categories))})")
            params.extend(self.exclude_categories)
        if self.seller_state:
            clauses.append(f"{alias}.seller_state = ?")
            params.append(self.seller_state)
        return clauses, params

    def describe(self) -> dict[str, Any]:
        return {k: v for k, v in self.__dict__.items() if v}


def where(clauses: list[str]) -> str:
    return ("WHERE " + " AND ".join(clauses)) if clauses else ""


# ---------------------------------------------------------------- execution


QUERY_SLOTS = threading.BoundedSemaphore(4)  # concurrent analytics queries per process
QUERY_DEADLINE_SECONDS = 15.0


# The analytics database is read-only while the app runs, so a query's result never changes.
# Keep recent results in memory, keyed by database file and its modification time (a rebuilt
# database never serves stale rows). Bounded in entries and rows per result.
_RESULTS: OrderedDict[tuple[Any, ...], tuple[list[dict[str, Any]], float]] = OrderedDict()
_RESULTS_LOCK = threading.Lock()
RESULT_CACHE_ENTRIES = 256
RESULT_CACHE_MAX_ROWS = 5000


def _result_key(sql: str, params: list[Any]) -> tuple[Any, ...] | None:
    try:
        path = settings.db_path
        return (str(path), os.stat(path).st_mtime_ns, sql, tuple(params))
    except (OSError, TypeError):
        return None


def clear_result_cache() -> None:
    with _RESULTS_LOCK:
        _RESULTS.clear()


def run(sql: str, params: list[Any]) -> tuple[list[dict[str, Any]], float]:
    """Run a read-only query with a concurrency cap and a hard deadline (results cached, see above)."""
    key = _result_key(sql, params)
    if key is not None:
        with _RESULTS_LOCK:
            hit = _RESULTS.get(key)
            if hit is not None:
                _RESULTS.move_to_end(key)
        if hit is not None:
            return [dict(r) for r in hit[0]], 0.0  # served from memory: no database time was spent
    rows, ms = _run_uncached(sql, params)
    if key is not None and len(rows) <= RESULT_CACHE_MAX_ROWS:
        with _RESULTS_LOCK:
            _RESULTS[key] = ([dict(r) for r in rows], ms)
            while len(_RESULTS) > RESULT_CACHE_ENTRIES:
                _RESULTS.popitem(last=False)
    return rows, ms


def _run_uncached(sql: str, params: list[Any]) -> tuple[list[dict[str, Any]], float]:
    if not QUERY_SLOTS.acquire(timeout=30):
        raise ToolError("The server is busy. Please try again in a moment.")
    t0 = time.perf_counter()
    try:
        with analytics_connection() as conn:
            deadline = t0 + QUERY_DEADLINE_SECONDS
            conn.set_progress_handler(lambda: 1 if time.perf_counter() > deadline else 0, 20_000)
            try:
                rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
            except sqlite3.OperationalError as e:
                if "interrupted" in str(e):
                    raise ToolError("That analysis took too long. Try a narrower date range or fewer metrics.") from None
                raise RuntimeError("The database query failed.") from e
    finally:
        QUERY_SLOTS.release()
    return rows, (time.perf_counter() - t0) * 1000


def clean(obj: Any) -> Any:
    """Replace NaN / infinity with None, recursively, so output is valid JSON."""
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    if isinstance(obj, dict):
        return {k: clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    return obj


def safe_json(obj: Any) -> str:
    return json.dumps(clean(obj), allow_nan=False, default=str)


def round_row(row: dict[str, Any], digits: int = 2) -> dict[str, Any]:
    return {k: (round(v, digits) if isinstance(v, float) else v) for k, v in row.items()}


def tidy_sql(sql: str) -> str:
    """Even out indentation for display: top-level clauses flush left, nested lines indented by 4."""
    lines = [ln.rstrip() for ln in sql.strip().splitlines() if ln.strip()]
    depth = [len(ln) - len(ln.lstrip()) for ln in lines]
    base = min(depth[1:], default=0)
    nested = [d for d in depth[1:] if d > base]
    step = min(nested, default=base) - base
    out = [lines[0].strip()]
    for ln, d in zip(lines[1:], depth[1:], strict=True):
        extra = d - base
        out.append(" " * (4 + extra - step if extra and step > 8 else extra) + ln.strip())
    return "\n".join(out)
