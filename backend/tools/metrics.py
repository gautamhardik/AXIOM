"""Grain-safe metric aggregation over the derived fact tables.

Every query is assembled only from the whitelisted fragments below; user input
reaches SQL exclusively through bound parameters.

The base relation ``b`` always has one row per order, or one row per
(order, group) when grouping by an item attribute (category, seller, seller
state). Item measures (revenue, freight, items) are summed per row before the
outer aggregation, so multi-item orders are never double counted and order
measures (reviews, delivery) are counted once per order and group.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from backend.tools.common import Filters, ToolError, ToolResult, round_row, run, tidy_sql, where


@dataclass(frozen=True)
class Metric:
    sql: str
    label: str
    unit: str  # "brl", "count", "days", "pct", "score", "ratio"
    higher_is_better: bool | None
    definition: str
    order_grain_only: bool = False


METRICS: dict[str, Metric] = {
    "revenue": Metric("SUM(b.s_revenue)", "Revenue", "brl", True, "Sum of item prices on delivered orders (freight excluded)"),
    "orders": Metric("COUNT(*)", "Orders", "count", True, "Number of delivered orders"),
    "items": Metric("SUM(b.s_items)", "Items sold", "count", True, "Number of items on delivered orders"),
    "aov": Metric("SUM(b.s_revenue) * 1.0 / NULLIF(COUNT(*), 0)", "Avg order value", "brl", True, "Revenue / delivered orders"),
    "avg_price": Metric("SUM(b.s_revenue) * 1.0 / NULLIF(SUM(b.s_items), 0)", "Avg item price", "brl", None, "Revenue / items sold"),
    "gmv": Metric("SUM(b.s_revenue + b.s_freight)", "GMV", "brl", True, "Item prices plus freight on delivered orders"),
    "freight": Metric("SUM(b.s_freight)", "Freight", "brl", None, "Sum of freight charged on delivered orders"),
    "avg_freight": Metric("AVG(b.s_freight)", "Avg freight per order", "brl", False, "Average freight charged per delivered order"),
    "freight_ratio": Metric(
        "100.0 * SUM(b.s_freight) / NULLIF(SUM(b.s_revenue), 0)", "Freight as % of revenue", "pct", False, "Freight / revenue x 100"
    ),
    "customers": Metric(
        "COUNT(DISTINCT b.customer_unique_id)", "Customers", "count", True, "Distinct customers (customer_unique_id) with a delivered order"
    ),
    "payment_value": Metric(
        "SUM(b.payment_value)", "Payments", "brl", True, "Sum of payments on delivered orders (includes freight)", order_grain_only=True
    ),
    "avg_review": Metric("AVG(b.review_score)", "Avg review", "score", True, "Mean review score (1-5) per delivered order"),
    "reviews": Metric("COUNT(b.review_score)", "Reviewed orders", "count", None, "Delivered orders with a review"),
    "positive_share": Metric(
        "100.0 * AVG(CASE WHEN b.review_score >= 4 THEN 1.0 WHEN b.review_score IS NOT NULL THEN 0.0 END)",
        "4-5 star share",
        "pct",
        True,
        "Share of reviewed orders scoring 4 or 5",
    ),
    "negative_share": Metric(
        "100.0 * AVG(CASE WHEN b.review_score <= 2 THEN 1.0 WHEN b.review_score IS NOT NULL THEN 0.0 END)",
        "1-2 star share",
        "pct",
        False,
        "Share of reviewed orders scoring 1 or 2",
    ),
    "avg_delivery_days": Metric(
        "AVG(b.delivery_days)", "Avg delivery time", "days", False, "Days from purchase to delivery to the customer"
    ),
    "on_time_rate": Metric("100.0 * AVG(1.0 - b.is_late)", "On-time rate", "pct", True, "Share delivered on or before the estimated date"),
    "late_rate": Metric("100.0 * AVG(b.is_late)", "Late rate", "pct", False, "Share delivered after the estimated date"),
    "items_per_order": Metric(
        "SUM(b.s_items) * 1.0 / NULLIF(COUNT(*), 0)", "Items per order", "number", None, "Items sold / delivered orders"
    ),
    "orders_per_customer": Metric(
        "COUNT(*) * 1.0 / NULLIF(COUNT(DISTINCT b.customer_unique_id), 0)",
        "Orders per customer",
        "number",
        True,
        "Delivered orders / distinct customers",
    ),
    "review_rate": Metric(
        "100.0 * COUNT(b.review_score) / NULLIF(COUNT(*), 0)", "Reviewed share", "pct", True, "Share of delivered orders with a review"
    ),
    "late_orders": Metric("SUM(b.is_late)", "Late orders", "count", False, "Delivered orders that arrived after the estimated date"),
    "avg_days_late": Metric(
        "AVG(CASE WHEN b.is_late = 1 THEN b.days_late END)",
        "Avg days late (late orders)",
        "days",
        False,
        "Average days past the estimate, late orders only",
    ),
}

ADDITIVE = frozenset({"revenue", "orders", "items", "freight", "gmv", "payment_value", "late_orders"})

TIME_GROUPS = {
    "day": "b.purchase_date",
    "week": "strftime('%Y-W%W', b.purchase_date)",
    "month": "b.purchase_month",
    "quarter": "substr(b.purchase_date, 1, 4) || '-Q' || ((CAST(substr(b.purchase_date, 6, 2) AS INTEGER) + 2) / 3)",
    "year": "substr(b.purchase_date, 1, 4)",
    "weekday": "strftime('%w', b.purchase_date)",
    "hour": "substr(b.purchase_ts, 12, 2)",
}
REGION_SQL = (
    "CASE WHEN b.customer_state IN ('AC','AM','AP','PA','RO','RR','TO') THEN 'North' "
    "WHEN b.customer_state IN ('AL','BA','CE','MA','PB','PE','PI','RN','SE') THEN 'Northeast' "
    "WHEN b.customer_state IN ('DF','GO','MS','MT') THEN 'Center-West' "
    "WHEN b.customer_state IN ('ES','MG','RJ','SP') THEN 'Southeast' "
    "WHEN b.customer_state IN ('PR','RS','SC') THEN 'South' END"
)
ORDER_GROUPS = {
    "customer_state": "b.customer_state",
    "customer_region": REGION_SQL,
    "delivery_status": "CASE WHEN b.is_late = 1 THEN 'Late' WHEN b.is_late = 0 THEN 'On time' END",
}
ITEM_GROUPS = {"category": "i.category", "seller": "i.seller_id", "seller_state": "i.seller_state"}

GROUP_COLUMN = {
    **{g: "period" for g in TIME_GROUPS},
    "weekday": "weekday",
    "hour": "hour",
    "customer_state": "state",
    "customer_region": "region",
    "delivery_status": "delivery",
    "category": "category",
    "seller": "seller_id",
    "seller_state": "seller_state",
}
GROUPS = ["none", *TIME_GROUPS, *ORDER_GROUPS, *ITEM_GROUPS]
WEEKDAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]


def is_time_group(group_by: str) -> bool:
    return group_by in TIME_GROUPS


def aggregate(
    metrics: list[str],
    group_by: str = "none",
    filters: Filters | None = None,
    sort_by: str | None = None,
    sort_order: str = "desc",
    limit: int | None = None,
    min_orders: int = 1,
    with_share: str | None = None,
    min_value: float | None = None,
    max_value: float | None = None,
) -> ToolResult:
    filters = filters or Filters()
    metrics = list(dict.fromkeys(metrics))
    unknown = [m for m in metrics if m not in METRICS]
    if unknown or not metrics:
        raise ToolError(f"Unknown metric(s): {', '.join(unknown) or '(none)'}. Available: {', '.join(METRICS)}.")
    if group_by not in GROUPS:
        raise ToolError(f"`group_by` must be one of: {', '.join(GROUPS)}.")

    item_conds, item_params = filters.item_clauses("i")
    item_scoped = group_by in ITEM_GROUPS or bool(item_conds)
    if item_scoped:
        bad = [m for m in metrics if METRICS[m].order_grain_only]
        if bad:
            raise ToolError(f"{', '.join(bad)} cannot be split by category or seller (payments are recorded per order).")
        grp = ITEM_GROUPS.get(group_by)
        grp_select = f", {grp} AS grp" if grp else ""
        grp_group = f", {grp}" if grp else ""
        base = f"""
            WITH x AS (
                SELECT i.order_id{grp_select}, SUM(i.price) AS s_revenue, SUM(i.freight) AS s_freight, COUNT(*) AS s_items
                FROM fact_items i
                {where(item_conds)}
                GROUP BY i.order_id{grp_group}
            ),
            b AS (SELECT o.*, x.s_revenue, x.s_freight, x.s_items{", x.grp" if grp else ""} FROM x JOIN fact_orders o ON o.order_id = x.order_id)
        """
        params: list[Any] = list(item_params)
    else:
        base = """
            WITH b AS (SELECT o.*, o.revenue AS s_revenue, o.freight AS s_freight, o.items AS s_items FROM fact_orders o)
        """
        params = []

    order_filter = Filters(filters.from_date, filters.to_date, filters.state, states=list(filters.states))  # item filters are in `x`
    conds, cparams = order_filter.order_clauses("b")
    conds.insert(0, "b.status = 'delivered'")

    group_expr = TIME_GROUPS.get(group_by) or ORDER_GROUPS.get(group_by) or ("b.grp" if group_by in ITEM_GROUPS else None)
    key = GROUP_COLUMN.get(group_by)
    select = [f"{group_expr} AS {key}"] if group_expr else []
    select += [f"{METRICS[m].sql} AS {m}" for m in metrics]
    if with_share and group_expr:
        if with_share not in ADDITIVE:
            raise ToolError(f"A share can only be computed for additive metrics, not `{with_share}`.")
        # Denominator = the whole selection, before HAVING / LIMIT drop any groups.
        select.append(
            f"100.0 * {METRICS[with_share].sql} / NULLIF((SELECT {METRICS[with_share].sql} FROM b {where(conds)}), 0) AS {with_share}_share"
        )
        params.extend(cparams)
    params.extend(cparams)
    if group_expr:
        select.append("COUNT(*) OVER () AS _groups")

    sql = f"{base}\nSELECT {', '.join(select)}\nFROM b\n{where(conds)}"
    if group_expr:
        sql += f"\nGROUP BY {group_expr}"
        having = []
        if group_by not in TIME_GROUPS:
            having.append(f"{group_expr} IS NOT NULL")
        if min_orders > 1:
            having.append("COUNT(*) >= ?")
            params.append(int(min_orders))
        value_key = sort_by if sort_by in metrics else metrics[0]
        if min_value is not None:
            having.append(f"{METRICS[value_key].sql} >= ?")
            params.append(float(min_value))
        if max_value is not None:
            having.append(f"{METRICS[value_key].sql} <= ?")
            params.append(float(max_value))
        if having:
            sql += "\nHAVING " + " AND ".join(having)
        if sort_by and sort_by not in metrics and sort_by != key:
            raise ToolError(f"`sort_by` must be one of the requested metrics: {', '.join(metrics)}.")
        direction = "ASC" if sort_order == "asc" else "DESC"
        if group_by in TIME_GROUPS and (not sort_by or sort_by == key):
            sql += f"\nORDER BY {key} ASC"
        elif sort_by and sort_by != key:
            sql += f"\nORDER BY {sort_by} IS NULL, {sort_by} {direction}, {key} ASC"
        else:
            sql += f"\nORDER BY {key} ASC"
        if limit:
            sql += "\nLIMIT ?"
            params.append(int(limit))

    rows, ms = run(sql, params)
    total_groups = rows[0].pop("_groups", len(rows)) if rows else 0
    for r in rows[1:]:
        r.pop("_groups", None)
    out = [round_row(r) for r in rows]
    if group_by == "weekday":
        for r in out:
            r["weekday"] = WEEKDAYS[int(r["weekday"])]
        order = {d: i for i, d in enumerate(WEEKDAYS[1:] + WEEKDAYS[:1])}
        if not sort_by or sort_by == key:
            out.sort(key=lambda r: order[r["weekday"]])
    if group_by == "seller" and out:
        _attach_seller_location(out)
    if not group_expr and out and all(v is None for v in out[0].values()):
        out = []

    result = ToolResult(
        rows=out,
        sql=tidy_sql(sql),
        params=params,
        definitions={m: METRICS[m].definition for m in metrics},
        summary={"total_groups": total_groups, "group_by": group_by, "group_key": key},
        elapsed_ms=ms,
    )
    if min_orders > 1 and group_expr:
        result.notes.append(f"Only groups with at least {min_orders} delivered orders are included.")
    if group_expr and (min_value is not None or max_value is not None):
        vk = sort_by if sort_by in metrics else metrics[0]
        bounds = " and ".join(
            x
            for x in [f"at least {min_value:g}" if min_value is not None else "", f"at most {max_value:g}" if max_value is not None else ""]
            if x
        )
        result.notes.append(f"Only groups whose {METRICS[vk].label.lower()} is {bounds} are included.")
    if item_scoped and group_by not in ITEM_GROUPS:
        result.notes.append("Revenue, freight and items count only the items matching the category / seller filter.")
    return result


def _attach_seller_location(rows: list[dict[str, Any]]) -> None:
    ids = [r["seller_id"] for r in rows]
    loc, _ = run(f"SELECT seller_id, seller_city, seller_state FROM sellers WHERE seller_id IN ({','.join('?' * len(ids))})", ids)
    by_id = {r["seller_id"]: r for r in loc}
    for r in rows:
        info = by_id.get(r["seller_id"], {})
        r["seller_city"] = info.get("seller_city")
        r["seller_state"] = info.get("seller_state")
