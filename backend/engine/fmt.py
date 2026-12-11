"""Labels, units and number formatting shared by narratives, tables and KPI tiles."""

from __future__ import annotations

from typing import Any

from backend.tools.metrics import METRICS

# Non-metric columns that tools return.
COLUMNS: dict[str, tuple[str, str]] = {
    "period": ("Period", "text"),
    "weekday": ("Day", "text"),
    "hour": ("Hour", "text"),
    "category": ("Category", "category"),
    "state": ("State", "text"),
    "seller_state": ("Seller state", "text"),
    "seller_id": ("Seller", "id"),
    "seller_city": ("City", "title"),
    "payment_type": ("Method", "title"),
    "installments": ("Installments", "count"),
    "payments": ("Payments", "count"),
    "total_value": ("Value", "brl"),
    "value_share": ("Share of value", "pct"),
    "avg_payment": ("Avg payment", "brl"),
    "avg_installments": ("Avg installments", "number"),
    "revenue_share": ("Share of revenue", "pct"),
    "score": ("Stars", "count"),
    "share": ("Share", "pct"),
    "repeat_customers": ("Repeat customers", "count"),
    "repeat_rate": ("Repeat rate", "pct"),
    "repeat_within_window": ("Repeat within window", "count"),
    "repeat_within_window_rate": ("Repeat within window", "pct"),
    "orders_per_customer": ("Orders per customer", "number"),
    "cohort": ("Cohort", "text"),
    "period_a": ("Before", "brl"),
    "period_b": ("After", "brl"),
    "change": ("Change", "brl"),
    "change_pct": ("Change %", "pct_signed"),
    "contribution_pct": ("Share of change", "pct_signed"),
    "label": ("Entity", "text"),
    "x": ("X", "number"),
    "y": ("Y", "number"),
    "first_order_date": ("First order", "text"),
    "last_order_date": ("Last order", "text"),
    "total_orders": ("All orders", "count"),
    "delivered_orders": ("Delivered orders", "count"),
    "delivered_revenue": ("Delivered revenue", "brl"),
    "sellers": ("Sellers", "count"),
    "categories": ("Categories", "count"),
    "states": ("States", "count"),
    "region": ("Region", "text"),
    "delivery": ("Delivery", "text"),
    "status": ("Status", "text"),
    "canceled": ("Canceled", "count"),
    "cancel_rate": ("Canceled share", "pct"),
    "undelivered_rate": ("Not delivered", "pct"),
    "products": ("Products", "count"),
    "item_value": ("Item value", "brl"),
}

# Dataset spellings shown as plain English.
CATEGORY_FIXES = {"fashio ": "fashion ", "costruction ": "construction ", "confort": "comfort"}


def label(key: str) -> str:
    if key in METRICS:
        return METRICS[key].label
    return COLUMNS.get(key, (key.replace("_", " ").capitalize(), "text"))[0]


def unit(key: str) -> str:
    if key in METRICS:
        return METRICS[key].unit
    return COLUMNS.get(key, ("", "text"))[1]


def pretty_category(name: str | None) -> str:
    if not name:
        return "—"
    s = name.replace("_", " ").replace(" 2", " (2)")
    for bad, good in CATEGORY_FIXES.items():
        s = s.replace(bad, good)
    return s.capitalize()


def compact(n: float) -> str:
    a = abs(n)
    if a >= 1e9:
        return f"{n / 1e9:.2f}B"
    if a >= 1e6:
        return f"{n / 1e6:.2f}M"
    if a >= 1e4:
        return f"{n / 1e3:.1f}K"
    return f"{n:,.2f}" if a % 1 else f"{n:,.0f}"


def fmt(value: Any, u: str, short: bool = False) -> str:
    if value is None:
        return "—"
    if u == "brl":
        return f"R$ {compact(value)}" if short else f"R$ {value:,.2f}"
    if u == "count":
        return compact(value) if short and abs(value) >= 1e5 else f"{value:,.0f}"
    if u == "pct":
        return f"{value:.1f}%"
    if u == "pct_signed":
        s = f"{value:+.1f}%"
        return "0.0%" if s in {"+0.0%", "-0.0%"} else s
    if u == "days":
        return f"{value:.1f} days"
    if u == "score":
        return f"{value:.2f} / 5"
    if u == "number":
        return f"{value:,.2f}"
    if u == "category":
        return pretty_category(value)
    if u == "title":
        return str(value).title()
    if u == "id":
        return str(value)[:8] + "…"
    return str(value)


def fmt_key(key: str, value: Any, short: bool = False) -> str:
    return fmt(value, unit(key), short)


def entity_name(row: dict[str, Any], key: str) -> str:
    v = row.get(key)
    if key == "category":
        return pretty_category(v)
    if key == "seller_id":
        city = row.get("seller_city")
        return f"Seller {str(v)[:8]}" + (f" ({str(city).title()}, {row.get('seller_state')})" if city else "")
    if key == "payment_type":
        return str(v).title()
    return str(v)
