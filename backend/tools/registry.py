"""Single source of truth for the analytics tools: implementation, description, JSON schema.

Used by the router (direct calls), the LLM planner (function-calling schemas)
and the MCP server (``backend/mcp/server.py``).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from backend.tools import analytics as a
from backend.tools.common import VALID_STATES, ToolError, ToolResult, clean, safe_json  # noqa: F401
from backend.tools.metrics import METRICS, TIME_GROUPS

DATE = {"type": "string", "description": "Inclusive date, YYYY-MM-DD (purchase date)"}
STATE = {"type": "string", "enum": sorted(VALID_STATES), "description": "Customer state code"}
SELLER_STATE = {"type": "string", "enum": sorted(VALID_STATES), "description": "Seller state code"}
CATEGORIES = {"type": "array", "items": {"type": "string"}, "description": "English category names, e.g. health_beauty"}
ORDER = {"type": "string", "enum": ["asc", "desc"]}
EXTRA_METRICS = {
    "type": "array",
    "items": {"type": "string"},
    "maxItems": 2,
    "description": "Extra metrics to show next to the ranking metric",
}
STATES = {
    "type": "array",
    "items": {"type": "string", "enum": sorted(VALID_STATES)},
    "maxItems": 27,
    "description": "Several customer state codes (e.g. a region); use instead of `state`",
}
EXCLUDE = {"type": "array", "items": {"type": "string"}, "description": "Category names to leave out"}
FILTERS = {
    "from_date": DATE,
    "to_date": DATE,
    "state": STATE,
    "states": STATES,
    "seller_state": SELLER_STATE,
    "categories": CATEGORIES,
    "exclude_categories": EXCLUDE,
}
THRESHOLDS = {
    "min_value": {"type": "number", "description": "Keep only groups whose sort_by metric is at least this value"},
    "max_value": {"type": "number", "description": "Keep only groups whose sort_by metric is at most this value"},
}


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    properties: dict[str, Any]
    fn: Callable[[dict[str, Any]], ToolResult]
    required: tuple[str, ...] = ()

    def run(self, args: dict[str, Any] | None) -> ToolResult:
        res = self.fn(self.normalise(args))
        res.rows = clean(res.rows)
        res.summary = clean(res.summary)
        return res

    def normalise(self, args: Any) -> dict[str, Any]:
        """Keep known arguments and check their basic JSON shape (deeper checks live in each tool)."""
        if args is None:
            return {}
        if not isinstance(args, dict):
            raise ToolError("Tool arguments must be a JSON object.")
        out: dict[str, Any] = {}
        for k, v in args.items():
            spec = self.properties.get(k)
            if spec is None or v in (None, "", []):
                continue
            kind = spec.get("type")
            if kind == "array":
                v = [v] if isinstance(v, str) else v
                if (
                    not isinstance(v, list)
                    or len(v) > spec.get("maxItems", 25)
                    or not all(isinstance(x, (str, int, float)) and not isinstance(x, bool) for x in v)
                ):
                    raise ToolError(f"`{k}` must be a short list of values.")
                v = [str(x)[:80] for x in v]
            elif kind == "number":
                if isinstance(v, bool) or not isinstance(v, (int, float, str)):
                    raise ToolError(f"`{k}` must be a number.")
            elif kind == "integer":
                if isinstance(v, bool) or not isinstance(v, (int, float, str)) or (isinstance(v, float) and not v == v):
                    raise ToolError(f"`{k}` must be a whole number.")
            elif kind == "string":
                if not isinstance(v, (str, int, float)) or isinstance(v, bool) or len(str(v)) > 80:
                    raise ToolError(f"`{k}` must be a short text value.")
                v = str(v)
            out[k] = v
        return out

    def schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {"type": "object", "properties": self.properties, "required": list(self.required)},
            },
        }


def _limit(default: int, hi: int = 100) -> dict[str, Any]:
    return {"type": "integer", "minimum": 1, "maximum": hi, "description": f"Rows to return (default {default})"}


TOOLS: dict[str, Tool] = {
    t.name: t
    for t in [
        Tool(
            "get_order_trends",
            "Totals or time series of order metrics (revenue, orders, average order value, customers, freight, "
            "reviews, delivery). group_by='none' returns a single total.",
            {
                "metrics": {"type": "array", "items": {"type": "string", "enum": sorted(METRICS)}, "maxItems": 6},
                "group_by": {"type": "string", "enum": ["none", *TIME_GROUPS]},
                **FILTERS,
            },
            a.get_order_trends,
        ),
        Tool(
            "get_product_category_performance",
            "Rank product categories by a metric (revenue, orders, average review, freight, delivery...).",
            {
                "sort_by": {
                    "type": "string",
                    "enum": [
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
                },
                "sort_order": ORDER,
                "limit": _limit(10),
                "metrics": EXTRA_METRICS,
                "min_orders": {"type": "integer", "minimum": 1, "description": "Ignore categories with fewer delivered orders"},
                **THRESHOLDS,
                **FILTERS,
            },
            a.get_product_category_performance,
        ),
        Tool(
            "get_seller_performance",
            "Rank sellers by revenue, orders, average review, delivery time or on-time rate.",
            {
                "sort_by": {
                    "type": "string",
                    "enum": [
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
                },
                "sort_order": ORDER,
                "limit": _limit(10),
                "metrics": EXTRA_METRICS,
                "min_orders": {"type": "integer", "minimum": 1, "description": "Ignore sellers with fewer delivered orders"},
                **THRESHOLDS,
                **FILTERS,
            },
            a.get_seller_performance,
        ),
        Tool(
            "get_customer_review_analysis",
            "Review scores: overall, the 1-5 star distribution (group_by='score'), or average score by month, state, category or seller.",
            {
                "group_by": {"type": "string", "enum": a.REVIEW_GROUPS},
                "sort_by": {"type": "string", "enum": ["avg_review", "reviews", "positive_share", "negative_share"]},
                "sort_order": ORDER,
                "limit": _limit(10),
                **FILTERS,
            },
            a.get_customer_review_analysis,
        ),
        Tool(
            "get_payment_breakdown",
            "Payment methods (credit card, boleto, voucher, debit card) by value share, or credit-card installments.",
            {"group_by": {"type": "string", "enum": ["payment_type", "installments"]}, **FILTERS},
            a.get_payment_breakdown,
        ),
        Tool(
            "get_state_performance",
            "Rank Brazilian states (customer state by default, or seller state) by revenue, orders, customers, "
            "average order value, reviews, freight or delivery metrics.",
            {
                "level": {"type": "string", "enum": ["customer_state", "seller_state", "customer_region"]},
                "sort_by": {
                    "type": "string",
                    "enum": [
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
                },
                "sort_order": ORDER,
                "limit": _limit(10, 27),
                "metrics": EXTRA_METRICS,
                "min_orders": {"type": "integer", "minimum": 1, "description": "Ignore states with fewer delivered orders"},
                **THRESHOLDS,
                **FILTERS,
            },
            a.get_state_performance,
        ),
        Tool(
            "get_delivery_performance",
            "Delivery speed and punctuality (on-time rate, late rate, average days, freight) by customer state, "
            "seller state, category or over time.",
            {
                "group_by": {"type": "string", "enum": a.DELIVERY_GROUPS},
                "sort_by": {
                    "type": "string",
                    "enum": ["orders", "avg_delivery_days", "on_time_rate", "late_rate", "late_orders", "avg_days_late", "avg_freight"],
                },
                "sort_order": ORDER,
                "limit": _limit(27),
                **FILTERS,
            },
            a.get_delivery_performance,
        ),
        Tool(
            "get_customer_retention",
            "Customer counts and repeat-purchase rate, optionally within N days of the first order, overall, by state "
            "or by first-purchase cohort month.",
            {
                "group_by": {"type": "string", "enum": ["none", "customer_state", "cohort_month"]},
                "window_days": {"type": "integer", "minimum": 1, "maximum": 730},
                "from_date": DATE,
                "to_date": DATE,
                "state": STATE,
                "states": STATES,
            },
            a.get_customer_retention,
        ),
        Tool(
            "analyze_relationship",
            "Correlation (Pearson and Spearman, with p-values) between two variables across sellers, categories, "
            "states or individual orders, e.g. delivery time vs review score.",
            {
                "x": {"type": "string", "enum": list(a.REL_VARS)},
                "y": {"type": "string", "enum": list(a.REL_VARS)},
                "level": {"type": "string", "enum": a.REL_LEVELS},
                "min_orders": {"type": "integer", "minimum": 1},
                **FILTERS,
            },
            a.analyze_relationship,
            ("x", "y"),
        ),
        Tool(
            "compare_periods",
            "Compare a metric between two date ranges and show which categories or states drove the change. "
            "Use to explain why a metric rose or fell.",
            {
                "metric": {"type": "string", "enum": a.COMPARE_METRICS},
                "by": {"type": "string", "enum": ["category", "customer_state", "seller_state", "none"]},
                "sort_order": {
                    "type": "string",
                    "enum": ["abs", "desc", "asc"],
                    "description": "Order groups by absolute change (default), biggest gain, or biggest fall",
                },
                "a_from": DATE,
                "a_to": DATE,
                "b_from": DATE,
                "b_to": DATE,
                "limit": _limit(8, 50),
                "state": STATE,
                "states": STATES,
                "seller_state": SELLER_STATE,
                "categories": CATEGORIES,
            },
            a.compare_periods,
            ("a_from", "a_to", "b_from", "b_to"),
        ),
        Tool(
            "get_order_status",
            "Orders by status (delivered, shipped, canceled, unavailable, ...) with counts and shares, or the canceled share "
            "by customer state or month; use for cancellation and order-status questions.",
            {"group_by": {"type": "string", "enum": ["none", "customer_state", "month"]}, **FILTERS},
            a.get_order_status,
        ),
        Tool(
            "get_dataset_metadata",
            "Dataset coverage: date range, years, order, customer, seller and category counts, currency.",
            {},
            a.get_dataset_metadata,
        ),
    ]
}


def run_tool(name: str, args: dict[str, Any] | None = None) -> ToolResult:
    tool = TOOLS.get(name)
    if not tool:
        raise ToolError(f"Unknown tool `{name}`.")
    return tool.run(args)


def llm_tool_schemas() -> list[dict[str, Any]]:
    return [t.schema() for t in TOOLS.values()]
