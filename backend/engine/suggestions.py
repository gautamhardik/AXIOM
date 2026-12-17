"""Follow-up question suggestions, derived from what was just answered.

Every suggestion is a question the parser can answer, so clicking one never
leads to a dead end.
"""

from __future__ import annotations

from typing import Any

from backend.engine.fmt import pretty_category
from backend.engine.parser import Plan

STARTERS = [
    {"label": "Monthly revenue in 2017", "query": "Show monthly revenue for 2017"},
    {"label": "Top categories by revenue", "query": "Top 10 categories by revenue"},
    {"label": "Worst states for on-time delivery", "query": "Which states have the worst on-time delivery?"},
    {"label": "Does slow delivery hurt reviews?", "query": "Do sellers with faster delivery get better reviews?"},
    {"label": "Payment methods", "query": "What share of payments are credit card vs boleto?"},
    {"label": "Business overview", "query": "Give me an overview of the business"},
]


def _q(label: str, query: str) -> dict[str, str]:
    return {"label": label, "query": query}


def suggest(plan: Plan | None, facts: dict[str, Any], rows: list[dict[str, Any]], asked: set[str]) -> list[dict[str, str]]:
    if plan is None:
        return [s for s in STARTERS if s["query"].lower() not in asked][:4]
    s = plan.slots
    out: list[dict[str, str]] = []
    period = f" in {s.period_label}" if s.period_label else ""
    tool = plan.tool

    if plan.kind == "timeseries":
        peak = facts.get("peak") or {}
        p = str(peak.get("period") or "")
        import calendar
        import re

        mm = re.fullmatch(r"([A-Z][a-z]{2}) (\d{4})", p)
        if mm:
            m, y = str(list(calendar.month_abbr).index(mm.group(1))), mm.group(2)
            out.append(
                _q(f"Why did {calendar.month_name[int(m)]} {y} peak?", f"Why did revenue rise in {calendar.month_name[int(m)]} {y}?")
            )
            out.append(
                _q(
                    f"Top categories in {calendar.month_abbr[int(m)]} {y}",
                    f"Top 10 categories by revenue in {calendar.month_name[int(m)]} {y}",
                )
            )
        metric = (plan.meta.get("show") or ["revenue"])[0]
        if metric != "aov":
            out.append(_q("Average order value by month", f"Average order value by month{period}"))
        if metric != "orders":
            out.append(_q("Orders by day of week", f"Orders by day of week{period}"))
        out.append(_q("Revenue by state", f"Revenue by state{period}"))
    elif tool == "get_product_category_performance" and rows:
        top = rows[0].get("category")
        name = pretty_category(top).lower()
        out.append(_q(f"Monthly revenue for {name}", f"{name} revenue by month"))
        out.append(_q(f"Review scores for {name}", f"Review score distribution for {name}"))
        out.append(_q("Categories with the worst reviews", "Which categories have the worst reviews?"))
        out.append(_q("Delivery speed by category", "Average delivery time by category"))
    elif tool == "get_seller_performance" and rows:
        out.append(_q("Fastest sellers", "Fastest sellers by delivery time"))
        out.append(_q("Sellers with the most bad reviews", "Which sellers get the most bad reviews?"))
        out.append(_q("Does delivery speed affect seller ratings?", "Do sellers with faster delivery get better reviews?"))
        out.append(_q("Revenue by seller state", "Revenue by seller state"))
    elif tool in {"get_delivery_performance", "get_state_performance"} and rows:
        worst = rows[0].get("state") or rows[0].get("seller_state")
        out.append(_q("Does late delivery hurt reviews?", "Does late delivery affect review scores?"))
        out.append(_q("Late deliveries by month", "Late delivery rate by month"))
        if worst:
            out.append(_q(f"Top categories in {worst}", f"Top 10 categories by revenue in {worst}"))
        out.append(_q("Average freight by state", "Average freight cost by state"))
    elif tool == "get_customer_review_analysis":
        out.append(_q("Categories with the worst reviews", "Which categories have the worst reviews?"))
        out.append(_q("Does delivery time affect reviews?", "Does delivery time affect review scores?"))
        out.append(_q("Review score by month", "Average review score by month"))
        out.append(_q("States with the lowest ratings", "Which states have the lowest review scores?"))
    elif tool == "get_payment_breakdown":
        out.append(_q("Credit-card installments", "How many installments do credit-card buyers use?"))
        out.append(_q("Average order value by month", "Average order value by month"))
        out.append(_q("Payment mix in 2018", "Payment methods in 2018"))
    elif tool == "analyze_relationship":
        out.append(_q("Late delivery vs reviews", "Does late delivery affect review scores?"))
        out.append(_q("Freight cost vs reviews", "Does freight cost affect review scores?"))
        out.append(_q("Worst states for on-time delivery", "Which states have the worst on-time delivery?"))
    elif tool == "compare_periods":
        drivers = facts.get("drivers") or []
        if drivers and drivers[0].get("category"):
            name = pretty_category(drivers[0]["category"]).lower()
            out.append(_q(f"Monthly revenue for {name}", f"{name} revenue by month"))
        out.append(_q("Monthly revenue trend", "Show monthly revenue"))
        out.append(_q("Compare by state", "Why did revenue change by state?"))
        out.append(_q("Average order value by month", "Average order value by month"))
    elif tool == "get_customer_retention":
        out.append(_q("Repeat rate by state", "Repeat purchase rate by state"))
        out.append(_q("Customers by state", "Which states have the most customers?"))
        out.append(_q("Average order value", "What is the average order value?"))
    elif plan.kind in {"kpi", "metadata"}:
        out.append(_q("Monthly revenue trend", "Show monthly revenue"))
        out.append(_q("Top categories by revenue", "Top 10 categories by revenue"))
        out.append(_q("Worst states for on-time delivery", "Which states have the worst on-time delivery?"))
        out.append(_q("Repeat purchase rate", "What is the repeat purchase rate?"))

    seen: set[str] = set()
    result = []
    for item in out:
        k = item["query"].lower()
        if k in asked or k in seen:
            continue
        seen.add(k)
        result.append(item)
    return result[:3]
