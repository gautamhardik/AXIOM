"""The analytics tools exposed to the router, the LLM planner and the MCP server.

Each tool validates its own arguments (raising ``ToolError`` with a user-safe
message) and returns a ``ToolResult``.
"""

from __future__ import annotations

import math
from datetime import date
from typing import Any

from backend.tools.common import (
    Filters,
    ToolError,
    ToolResult,
    as_choice,
    as_date,
    as_int,
    round_row,
    run,
    tidy_sql,
    where,
)
from backend.tools.metrics import ADDITIVE, METRICS, TIME_GROUPS, aggregate
from backend.tools.stats import correlate

TIME_GRAINS = ["none", *TIME_GROUPS]
ORDER_FILTERS = ("from_date", "to_date", "state", "categories", "seller_state")


def _metric_list(args: dict[str, Any], default: list[str], allowed: list[str] | None = None) -> list[str]:
    raw = args.get("metrics") or args.get("metric") or default
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, (list, tuple)) or not all(isinstance(m, str) for m in raw):
        raise ToolError("`metrics` must be a list of metric names.")
    out: list[str] = []
    for m in raw:
        m = str(m).strip().lower()
        if m == "both":
            out += ["revenue", "orders"]
            continue
        if m not in METRICS or (allowed and m not in allowed):
            choices = allowed or list(METRICS)
            raise ToolError(f"Unknown metric `{m}`. Choose from: {', '.join(choices)}.")
        out.append(m)
    if len(out) > 6:
        raise ToolError("At most six metrics can be requested at once.")
    return out


def _as_float(value: Any, name: str) -> float | None:
    if value is None or value == "":
        return None
    try:
        v = float(value)
    except (TypeError, ValueError, OverflowError):
        raise ToolError(f"`{name}` must be a number.") from None
    if not math.isfinite(v):
        raise ToolError(f"`{name}` must be a finite number.")
    return v


# ----------------------------------------------------------------- trends


def get_order_trends(args: dict[str, Any]) -> ToolResult:
    metrics = _metric_list(args, ["revenue", "orders"])
    group_by = as_choice(args.get("group_by"), "group_by", TIME_GRAINS, "month")
    filters = Filters.from_args(args, ORDER_FILTERS)
    res = aggregate(metrics, group_by, filters, limit=as_int(args.get("limit"), "limit", 0, 0, 1000) or None)
    res.summary["metrics"] = metrics
    return res


# ----------------------------------------------------------------- rankings


def _ranking(
    args: dict[str, Any], group_by: str, default_metrics: list[str], sort_default: str, allowed_sorts: list[str], share: str | None
) -> ToolResult:
    sort_by = as_choice(args.get("sort_by"), "sort_by", allowed_sorts, sort_default)
    sort_order = as_choice(args.get("sort_order"), "sort_order", ["asc", "desc"], "desc")
    limit = as_int(args.get("limit"), "limit", 10, 1, 100)
    min_orders = as_int(args.get("min_orders"), "min_orders", 1, 1, 10_000)
    filters = Filters.from_args(args, ORDER_FILTERS)
    requested = _metric_list(args, [], allowed_sorts) if (args.get("metrics") or args.get("metric")) else []
    metrics = list(dict.fromkeys([sort_by, *requested, *default_metrics]))
    min_value = _as_float(args.get("min_value"), "min_value")
    max_value = _as_float(args.get("max_value"), "max_value")
    res = aggregate(
        metrics,
        group_by,
        filters,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        min_orders=min_orders,
        with_share=share,
        min_value=min_value,
        max_value=max_value,
    )
    res.summary.update({"sort_by": sort_by, "sort_order": sort_order, "limit": limit, "metrics": metrics})
    return res


def get_product_category_performance(args: dict[str, Any]) -> ToolResult:
    return _ranking(
        args,
        "category",
        ["revenue", "orders", "items", "aov", "avg_review"],
        "revenue",
        [
            "revenue",
            "orders",
            "items",
            "aov",
            "avg_price",
            "freight",
            "avg_freight",
            "freight_ratio",
            "avg_review",
            "negative_share",
            "positive_share",
            "avg_delivery_days",
            "on_time_rate",
            "late_rate",
            "late_orders",
            "reviews",
            "customers",
        ],
        "revenue",
    )


def get_seller_performance(args: dict[str, Any]) -> ToolResult:
    return _ranking(
        args,
        "seller",
        ["revenue", "orders", "avg_review", "avg_delivery_days", "on_time_rate"],
        "revenue",
        [
            "revenue",
            "orders",
            "items",
            "aov",
            "avg_review",
            "negative_share",
            "avg_delivery_days",
            "on_time_rate",
            "late_rate",
            "late_orders",
            "reviews",
            "avg_freight",
            "customers",
        ],
        "revenue",
    )


def get_state_performance(args: dict[str, Any]) -> ToolResult:
    level = as_choice(args.get("level"), "level", ["customer_state", "seller_state", "customer_region"], "customer_state")
    return _ranking(
        args,
        level,
        ["revenue", "orders", "customers", "aov"],
        "revenue",
        [
            "revenue",
            "orders",
            "customers",
            "aov",
            "items",
            "freight",
            "avg_freight",
            "freight_ratio",
            "avg_review",
            "negative_share",
            "avg_delivery_days",
            "on_time_rate",
            "late_rate",
            "late_orders",
            "reviews",
            "gmv",
            "positive_share",
            "orders_per_customer",
            "items_per_order",
        ],
        "revenue",
    )


DELIVERY_GROUPS = ["customer_state", "seller_state", "category", "month", "quarter", "year", "none"]


def get_delivery_performance(args: dict[str, Any]) -> ToolResult:
    group_by = as_choice(args.get("group_by"), "group_by", [*DELIVERY_GROUPS, "state"], "customer_state")
    group_by = "customer_state" if group_by == "state" else group_by
    metrics = ["orders", "avg_delivery_days", "on_time_rate", "late_rate", "late_orders", "avg_days_late", "avg_freight"]
    sort_by = as_choice(args.get("sort_by"), "sort_by", metrics, "on_time_rate")
    sort_order = as_choice(args.get("sort_order"), "sort_order", ["asc", "desc"], "asc")
    filters = Filters.from_args(args, ORDER_FILTERS)
    time_group = group_by in TIME_GROUPS
    limit = None if time_group or group_by == "none" else as_int(args.get("limit"), "limit", 27, 1, 100)
    min_orders = as_int(args.get("min_orders"), "min_orders", 1 if time_group else 20, 1, 10_000)
    res = aggregate(
        metrics, group_by, filters, sort_by=None if time_group else sort_by, sort_order=sort_order, limit=limit, min_orders=min_orders
    )
    res.rows = [r for r in res.rows if r.get("orders")]
    res.summary.update({"sort_by": sort_by, "sort_order": sort_order, "metrics": metrics})
    return res


# ----------------------------------------------------------------- reviews

REVIEW_GROUPS = ["overall", "score", "month", "quarter", "customer_state", "state", "category", "seller", "delivery_status"]


def get_customer_review_analysis(args: dict[str, Any]) -> ToolResult:
    group_by = as_choice(args.get("group_by"), "group_by", REVIEW_GROUPS, "overall")
    group_by = "customer_state" if group_by == "state" else group_by
    filters = Filters.from_args(args, ORDER_FILTERS)
    if group_by == "score":
        return _review_distribution(filters)
    metrics = ["avg_review", "reviews", "positive_share", "negative_share"]
    sort_by = as_choice(args.get("sort_by"), "sort_by", metrics, "avg_review" if group_by != "overall" else "reviews")
    sort_order = as_choice(args.get("sort_order"), "sort_order", ["asc", "desc"], "desc")
    time_group = group_by in TIME_GROUPS
    limit = None if time_group or group_by == "overall" else as_int(args.get("limit"), "limit", 10, 1, 100)
    min_orders = as_int(
        args.get("min_orders"), "min_orders", 1 if time_group or group_by in {"overall", "delivery_status"} else 30, 1, 10_000
    )
    res = aggregate(
        metrics,
        "none" if group_by == "overall" else group_by,
        filters,
        sort_by=None if time_group else sort_by,
        sort_order=sort_order,
        limit=limit,
        min_orders=min_orders,
    )
    res.summary.update({"sort_by": sort_by, "sort_order": sort_order, "metrics": metrics})
    return res


def _review_distribution(filters: Filters) -> ToolResult:
    conds, params = filters.order_clauses("o")
    conds.insert(0, "o.status = 'delivered'")
    sql = f"""
        SELECT r.review_score AS score,
               COUNT(*) AS reviews,
               100.0 * COUNT(*) / SUM(COUNT(*)) OVER () AS share
        FROM order_reviews r
        JOIN fact_orders o ON o.order_id = r.order_id
        {where(conds)} AND r.review_score IS NOT NULL
        GROUP BY r.review_score
        ORDER BY r.review_score DESC
    """
    rows, ms = run(sql, params)
    out = [round_row(r) for r in rows]
    total = sum(r["reviews"] for r in out)
    mean = sum(r["score"] * r["reviews"] for r in out) / total if total else None
    return ToolResult(
        rows=out,
        sql=tidy_sql(sql),
        params=params,
        elapsed_ms=ms,
        definitions={"reviews": "Review records on delivered orders", "share": "Share of all reviews in the selection (%)"},
        summary={
            "group_by": "score",
            "group_key": "score",
            "total_reviews": total,
            "mean_score": round(mean, 2) if mean else None,
            "metrics": ["reviews", "share"],
        },
    )


# ----------------------------------------------------------------- payments


def get_payment_breakdown(args: dict[str, Any]) -> ToolResult:
    group_by = as_choice(args.get("group_by"), "group_by", ["payment_type", "installments"], "payment_type")
    filters = Filters.from_args(args, ORDER_FILTERS)
    conds, params = filters.order_clauses("o")
    conds.insert(0, "o.status = 'delivered'")
    total_rows, _ = run(f"SELECT COUNT(*) AS n FROM fact_orders o {where(conds)}", list(params))
    total_orders = total_rows[0]["n"] if total_rows else 0
    conds.append("p.payment_type <> 'not_defined'")
    if group_by == "installments":
        conds.append("p.payment_type = 'credit_card'")
        key = "CAST(p.payment_installments AS INTEGER)"
        col = "installments"
    else:
        key, col = "p.payment_type", "payment_type"
    sql = f"""
        SELECT {key} AS {col},
               COUNT(*) AS payments,
               COUNT(DISTINCT p.order_id) AS orders,
               SUM(p.payment_value) AS total_value,
               100.0 * SUM(p.payment_value) / SUM(SUM(p.payment_value)) OVER () AS value_share,
               AVG(p.payment_value) AS avg_payment,
               AVG(p.payment_installments) AS avg_installments
        FROM order_payments p
        JOIN fact_orders o ON o.order_id = p.order_id
        {where(conds)}
        GROUP BY {key}
        ORDER BY {"installments ASC" if col == "installments" else "total_value DESC"}
    """
    rows, ms = run(sql, params)
    out = [round_row(r) for r in rows]
    if col == "payment_type":
        for r in out:
            r["payment_type"] = r["payment_type"].replace("_", " ")
    return ToolResult(
        rows=out,
        sql=tidy_sql(sql),
        params=params,
        elapsed_ms=ms,
        definitions={
            "total_value": "Sum of payment values (includes freight) on delivered orders",
            "value_share": "Share of total payment value (%)",
            "payments": "Payment records (an order can be paid with several methods)",
        },
        summary={
            "group_by": group_by,
            "group_key": col,
            "metrics": ["total_value", "value_share", "payments", "orders"],
            "total_orders": total_orders,
        },
        notes=(
            ["Payments are recorded per order, so an order that includes a matching item counts with its full payment."]
            if filters.categories or filters.seller_state
            else []
        ),
    )


# ----------------------------------------------------------------- customers


def get_customer_retention(args: dict[str, Any]) -> ToolResult:
    group_by = as_choice(args.get("group_by"), "group_by", ["none", "customer_state", "state", "cohort_month"], "none")
    group_by = "customer_state" if group_by == "state" else group_by
    window_days = as_int(args.get("window_days"), "window_days", 0, 0, 730)
    filters = Filters.from_args(args, ("from_date", "to_date", "state"))
    conds, params = filters.order_clauses("o")
    conds.insert(0, "o.status = 'delivered'")
    group_col = {"none": None, "customer_state": "first_state", "cohort_month": "substr(first_date, 1, 7)"}[group_by]
    label = {"customer_state": "state", "cohort_month": "cohort"}.get(group_by)
    window_expr = (
        f"SUM(CASE WHEN second_date IS NOT NULL AND julianday(second_date) - julianday(first_date) <= {window_days} THEN 1 ELSE 0 END)"
        if window_days
        else "NULL"
    )
    sql = f"""
        WITH seq AS (
            SELECT o.customer_unique_id AS cid, o.customer_state, o.purchase_ts,
                   ROW_NUMBER() OVER (PARTITION BY o.customer_unique_id ORDER BY o.purchase_ts) AS n
            FROM fact_orders o
            {where(conds)}
        ),
        per_customer AS (
            SELECT cid,
                   MAX(CASE WHEN n = 1 THEN purchase_ts END) AS first_date,
                   MAX(CASE WHEN n = 2 THEN purchase_ts END) AS second_date,
                   MAX(CASE WHEN n = 1 THEN customer_state END) AS first_state,
                   COUNT(*) AS orders
            FROM seq GROUP BY cid
        )
        SELECT {f"{group_col} AS {label}," if group_col else ""}
               COUNT(*) AS customers,
               SUM(orders >= 2) AS repeat_customers,
               100.0 * SUM(orders >= 2) / COUNT(*) AS repeat_rate,
               {window_expr} AS repeat_within_window,
               AVG(orders) AS orders_per_customer
        FROM per_customer
        {f"GROUP BY {group_col} HAVING COUNT(*) >= 50 ORDER BY {label}" if group_col else ""}
    """
    rows, ms = run(sql, params)
    rows = [r for r in rows if r.get("customers")]
    out = []
    for r in rows:
        r = round_row(r, 3)
        if window_days:
            r["repeat_within_window_rate"] = round(100.0 * r["repeat_within_window"] / r["customers"], 2) if r["customers"] else None
        else:
            r.pop("repeat_within_window", None)
        r["repeat_rate"] = round(r["repeat_rate"], 2) if r["repeat_rate"] is not None else None
        out.append(r)
    if group_by == "customer_state":
        out.sort(key=lambda r: -(r["repeat_rate"] or 0))
    defs = {
        "customers": "Distinct customers (customer_unique_id) with at least one delivered order in the selection",
        "repeat_rate": "Share of those customers with 2 or more delivered orders (%)",
    }
    if window_days:
        defs["repeat_within_window_rate"] = f"Share whose second delivered order came within {window_days} days of the first (%)"
    notes = []
    if group_by == "cohort_month":
        notes.append("Later cohorts have had less time to come back before the data ends, so their repeat rates are lower by construction.")
    if filters.from_date or filters.to_date:
        notes.append("Only orders inside the selected dates count, both first and repeat purchases.")
    return ToolResult(
        notes=notes,
        rows=out,
        sql=tidy_sql(sql),
        params=params,
        elapsed_ms=ms,
        definitions=defs,
        summary={
            "group_by": group_by,
            "group_key": label,
            "window_days": window_days,
            "metrics": ["repeat_rate", "customers", "repeat_customers"],
        },
    )


# ----------------------------------------------------------------- relationships

REL_LEVELS = ["seller", "category", "customer_state", "order"]
REL_VARS = {
    "delivery_days": ("avg_delivery_days", "delivery_days", "Delivery time (days)"),
    "days_late": ("avg_days_late", "days_late", "Days late"),
    "on_time_rate": ("on_time_rate", None, "On-time rate (%)"),
    "review_score": ("avg_review", "review_score", "Review score"),
    "freight": ("avg_freight", "freight", "Freight (R$)"),
    "order_value": ("aov", "revenue", "Order value (R$)"),
    "items": (None, "items", "Items per order"),
    "orders": ("orders", None, "Orders"),
    "revenue": ("revenue", None, "Revenue (R$)"),
    "late_rate": ("late_rate", "is_late", "Late-delivery rate (%)"),
}


def analyze_relationship(args: dict[str, Any]) -> ToolResult:
    x = as_choice(args.get("x"), "x", list(REL_VARS), "delivery_days")
    y = as_choice(args.get("y"), "y", list(REL_VARS), "review_score")
    if x == y:
        raise ToolError("`x` and `y` must be different variables.")
    level = as_choice(args.get("level"), "level", REL_LEVELS, "seller")
    filters = Filters.from_args(args, ORDER_FILTERS)

    if level == "order":
        cx, cy = REL_VARS[x][1], REL_VARS[y][1]
        if not cx or not cy:
            raise ToolError(f"`{x if not cx else y}` is only available for seller, category or state level.")
        conds, params = filters.order_clauses("o")
        conds += ["o.status = 'delivered'", f"o.{cx} IS NOT NULL", f"o.{cy} IS NOT NULL"]
        sql = f"SELECT o.{cx} AS x, o.{cy} AS y FROM fact_orders o {where(conds)}"
        rows, ms = run(sql, params)
        pts = [(float(r["x"]), float(r["y"])) for r in rows]
        sql_shown = tidy_sql(sql)
    else:
        mx, my = REL_VARS[x][0], REL_VARS[y][0]
        if not mx or not my:
            raise ToolError(f"`{x if not mx else y}` is only available at order level.")
        min_orders = as_int(args.get("min_orders"), "min_orders", 20 if level == "seller" else 30, 1, 10_000)
        res = aggregate(list(dict.fromkeys([mx, my, "orders"])), level, filters, min_orders=min_orders)
        key = res.summary["group_key"]
        pts, labels = [], []
        for r in res.rows:
            if r.get(mx) is not None and r.get(my) is not None:
                pts.append((float(r[mx]), float(r[my])))
                labels.append(r[key])
        ms, sql_shown, params = res.elapsed_ms, res.sql, res.params

    if len(pts) < 5:
        raise ToolError("Not enough data points for a correlation with these filters.")
    stats = correlate([p[0] for p in pts], [p[1] for p in pts])
    # Keep the chart readable: at most 600 points, sampled evenly.
    step = max(1, math.ceil(len(pts) / 600))
    if level == "order":
        sample = [{"x": round(px, 2), "y": round(py, 2)} for px, py in pts[::step]]
    else:
        sample = [{"label": lbl, "x": round(px, 2), "y": round(py, 2)} for (px, py), lbl in list(zip(pts, labels, strict=False))[::step]]
    stats = {k: (round(v, 4) if isinstance(v, float) and not math.isnan(v) else v) for k, v in stats.items()}
    return ToolResult(
        rows=sample,
        sql=sql_shown,
        params=params,
        elapsed_ms=ms,
        definitions={"x": REL_VARS[x][2], "y": REL_VARS[y][2]},
        summary={
            "x": x,
            "y": y,
            "x_label": REL_VARS[x][2],
            "y_label": REL_VARS[y][2],
            "level": level,
            "stats": stats,
            "points_total": len(pts),
            "points_shown": len(sample),
        },
        notes=["Correlation is observational and does not show cause and effect."]
        + ([f"Only {level}s with at least {min_orders} delivered orders are included."] if level != "order" else []),
    )


# ----------------------------------------------------------------- comparisons

COMPARE_METRICS = [
    "revenue",
    "orders",
    "items",
    "freight",
    "customers",
    "aov",
    "avg_price",
    "avg_review",
    "avg_delivery_days",
    "on_time_rate",
    "late_rate",
    "avg_freight",
]


def compare_periods(args: dict[str, Any]) -> ToolResult:
    metric = as_choice(args.get("metric"), "metric", COMPARE_METRICS, "revenue")
    by = as_choice(args.get("by"), "by", ["category", "customer_state", "seller_state", "none"], "category")
    sort_order = as_choice(args.get("sort_order"), "sort_order", ["abs", "desc", "asc"], "abs")
    additive = metric in ADDITIVE
    a_from, a_to = as_date(args.get("a_from"), "a_from"), as_date(args.get("a_to"), "a_to")
    b_from, b_to = as_date(args.get("b_from"), "b_from"), as_date(args.get("b_to"), "b_to")
    if not all([a_from, a_to, b_from, b_to]):
        raise ToolError("Both periods need a start and end date (a_from, a_to, b_from, b_to).")
    if a_from > a_to or b_from > b_to:
        raise ToolError("Each period must start on or before its end date.")
    limit = as_int(args.get("limit"), "limit", 8, 1, 50)
    base = Filters.from_args(args, ("state", "categories", "seller_state"))

    def period(f: str, t: str, group: str, metrics: list[str]) -> ToolResult:
        flt = Filters(f, t, base.state, base.seller_state, base.categories, list(base.states), list(base.exclude_categories))
        # Averages over a handful of orders swing wildly; require 30 orders per group for them.
        return aggregate(metrics, group, flt, min_orders=1 if additive or group == "none" else 30)

    tot_metrics = list(dict.fromkeys([metric, "revenue", "orders", "aov"]))
    ta = period(a_from, a_to, "none", tot_metrics)
    tb = period(b_from, b_to, "none", tot_metrics)
    total_a = ta.rows[0] if ta.rows else {}
    total_b = tb.rows[0] if tb.rows else {}
    va, vb = total_a.get(metric) or 0, total_b.get(metric) or 0

    rows: list[dict[str, Any]] = []
    key = None
    if by != "none":
        ra, rb = period(a_from, a_to, by, [metric]), period(b_from, b_to, by, [metric])
        key = ra.summary["group_key"]
        ga = {r[key]: r[metric] for r in ra.rows}
        gb = {r[key]: r[metric] for r in rb.rows}
        delta_total = vb - va
        for g in (set(ga) | set(gb)) if additive else (set(ga) & set(gb)):
            a, b = ga.get(g) or 0, gb.get(g) or 0
            rows.append(
                {
                    key: g,
                    "period_a": round(a, 2),
                    "period_b": round(b, 2),
                    "change": round(b - a, 2),
                    "change_pct": round(100.0 * (b - a) / a, 1) if a else None,
                    "contribution_pct": round(100.0 * (b - a) / delta_total, 1) if (delta_total and additive) else None,
                }
            )
        if not additive:
            for r in rows:
                r.pop("contribution_pct")
        sort_key = {"abs": lambda r: -abs(r["change"]), "desc": lambda r: -r["change"], "asc": lambda r: r["change"]}[sort_order]
        rows.sort(key=sort_key)
        rows = rows[:limit]
    summary = {
        "metric": metric,
        "by": by,
        "group_key": key,
        "a": {"from": a_from, "to": a_to, **total_a},
        "b": {"from": b_from, "to": b_to, **total_b},
        "change": round(vb - va, 2),
        "change_pct": round(100.0 * (vb - va) / va, 1) if va else None,
        "additive": additive,
        "sort_order": sort_order,
    }
    if metric == "revenue" and total_a.get("orders") and total_b.get("orders"):
        # Log decomposition: revenue = orders x average order value.
        oa, ob, aa, ab = total_a["orders"], total_b["orders"], total_a["aov"], total_b["aov"]
        if va > 0 and vb > 0 and aa and ab and va != vb:
            ln_total = math.log(vb / va)
            summary["volume_effect_pct"] = round(100.0 * math.log(ob / oa) / ln_total, 1)
            summary["value_effect_pct"] = round(100.0 * math.log(ab / aa) / ln_total, 1)
        summary["orders_change_pct"] = round(100.0 * (ob - oa) / oa, 1)
        summary["aov_change_pct"] = round(100.0 * (ab - aa) / aa, 1) if aa else None
    if not additive and by != "none":
        notes_extra = ["Groups need at least 30 delivered orders in each period to be compared."]
    else:
        notes_extra = []
    days_a = (date.fromisoformat(a_to) - date.fromisoformat(a_from)).days + 1
    days_b = (date.fromisoformat(b_to) - date.fromisoformat(b_from)).days + 1
    notes = notes_extra
    if abs(days_a - days_b) > 0.1 * max(days_a, days_b):
        notes.append(f"The periods differ in length ({days_a} vs {days_b} days), so totals are not directly comparable.")
    return ToolResult(
        notes=notes,
        rows=rows,
        sql=ta.sql,
        params=ta.params,
        elapsed_ms=ta.elapsed_ms + tb.elapsed_ms,
        definitions={metric: METRICS[metric].definition, "contribution_pct": "Share of the total change explained by the group (%)"},
        summary=summary,
    )


# ----------------------------------------------------------------- order status


STATUS_GROUPS = {"customer_state": ("o.customer_state", "state"), "month": ("substr(o.purchase_date, 1, 7)", "period")}


def get_order_status(args: dict[str, Any]) -> ToolResult:
    filters = Filters.from_args(args, ORDER_FILTERS)
    group_by = as_choice(args.get("group_by"), "group_by", ["none", *STATUS_GROUPS], "none")
    if group_by != "none":
        return _status_by(filters, group_by)
    conds, params = filters.order_clauses("o")
    sql = f"""
        SELECT o.status AS status,
               COUNT(*) AS orders,
               100.0 * COUNT(*) / SUM(COUNT(*)) OVER () AS share,
               SUM(o.revenue) AS item_value
        FROM fact_orders o
        {where(conds)}
        GROUP BY o.status
        ORDER BY orders DESC
    """
    rows, ms = run(sql, params)
    out = [round_row(r) for r in rows]
    return ToolResult(
        rows=out,
        sql=tidy_sql(sql),
        params=params,
        elapsed_ms=ms,
        definitions={
            "orders": "Orders placed (all statuses)",
            "share": "Share of all orders in the selection (%)",
            "item_value": "Sum of item prices on those orders",
        },
        summary={
            "group_by": "status",
            "group_key": "status",
            "total_orders": sum(r["orders"] for r in out),
            "metrics": ["orders", "share"],
        },
        notes=["This counts every order placed, not only delivered ones; elsewhere revenue uses delivered orders only."],
    )


def _status_by(filters: Filters, group_by: str) -> ToolResult:
    expr, key = STATUS_GROUPS[group_by]
    conds, params = filters.order_clauses("o")
    order = f"{key} ASC" if group_by == "month" else "cancel_rate DESC, orders DESC"
    sql = f"""
        SELECT {expr} AS {key},
               COUNT(*) AS orders,
               SUM(o.status = 'canceled') AS canceled,
               100.0 * AVG(o.status = 'canceled') AS cancel_rate,
               100.0 * AVG(o.status <> 'delivered') AS undelivered_rate
        FROM fact_orders o
        {where(conds)}
        GROUP BY {expr}
        HAVING COUNT(*) >= ?
        ORDER BY {order}
    """
    params = [*params, 1 if group_by == "month" else 30]
    rows, ms = run(sql, params)
    return ToolResult(
        rows=[round_row(r) for r in rows],
        sql=tidy_sql(sql),
        params=params,
        elapsed_ms=ms,
        definitions={
            "cancel_rate": "Canceled orders / all orders placed (%)",
            "undelivered_rate": "Orders not (yet) delivered, any status (%)",
        },
        summary={
            "group_by": group_by,
            "group_key": key,
            "sort_by": "cancel_rate",
            "sort_order": "desc",
            "metrics": ["cancel_rate", "orders"],
        },
        notes=["Counts every order placed, not only delivered ones."]
        + (["States with fewer than 30 orders are left out."] if group_by != "month" else []),
    )


# ----------------------------------------------------------------- metadata


def get_dataset_metadata(args: dict[str, Any] | None = None) -> ToolResult:
    sql = """
        SELECT
          (SELECT MIN(purchase_date) FROM fact_orders WHERE status = 'delivered') AS first_order_date,
          (SELECT MAX(purchase_date) FROM fact_orders WHERE status = 'delivered') AS last_order_date,
          (SELECT COUNT(*) FROM fact_orders) AS total_orders,
          (SELECT COUNT(*) FROM fact_orders WHERE status = 'delivered') AS delivered_orders,
          (SELECT ROUND(SUM(revenue), 2) FROM fact_orders WHERE status = 'delivered') AS delivered_revenue,
          (SELECT COUNT(DISTINCT customer_unique_id) FROM fact_orders WHERE status = 'delivered') AS customers,
          (SELECT COUNT(DISTINCT seller_id) FROM fact_items) AS sellers,
          (SELECT COUNT(*) FROM products) AS products,
          (SELECT COUNT(DISTINCT category) FROM fact_items WHERE category <> 'uncategorized') AS categories,
          (SELECT COUNT(DISTINCT customer_state) FROM fact_orders) AS states
    """
    rows, ms = run(sql, [])
    row = rows[0]
    years, _ = run("SELECT DISTINCT substr(purchase_date, 1, 4) AS y FROM fact_orders WHERE status = 'delivered' ORDER BY y", [])
    row["years"] = [r["y"] for r in years]
    row["currency"] = "BRL (R$)"
    return ToolResult(
        rows=[row],
        sql=tidy_sql(sql),
        elapsed_ms=ms,
        summary={"group_by": "none"},
        definitions={"delivered_revenue": METRICS["revenue"].definition},
    )


def list_categories() -> list[str]:
    rows, _ = run("SELECT DISTINCT category FROM fact_items WHERE category <> 'uncategorized' ORDER BY category", [])
    return [r["category"] for r in rows]
