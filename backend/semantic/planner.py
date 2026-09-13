"""
PISTA Phase 3 - Semantic Planner & Capability Router
Routes incoming analytical requests:
1. If matching one of the 6 fixed tools -> Routes to deterministic MCP tool.
2. If genuine semantic analytical query -> Translates to SemanticQuery IR.
3. If Tier C (NLP on review text, predictive modeling, writes) -> Returns deterministic refusal.
"""

import re
from typing import Dict, Any, Optional, Tuple, Literal
from pydantic import BaseModel
from backend.semantic.query_ir import SemanticQuery, SemanticMetric, SemanticFilter, FilterOperator, SemanticOrderBy, OrderDirection


class RoutingDecision(BaseModel):
    destination: Literal["mcp_tool", "semantic_query", "refusal"]
    tool_name: Optional[str] = None
    tool_args: Optional[Dict[str, Any]] = None
    semantic_query: Optional[SemanticQuery] = None
    refusal_reason: Optional[str] = None


class SemanticPlanner:
    """
    Intelligent Capability Router and Semantic Planner.
    Strictly prevents arbitrary text-to-SQL; emits structured SemanticQuery IR only.
    """

    # Tier C prohibited patterns
    UNSUPPORTED_NLP_PATTERNS = [
        r"what words", r"most frequent words", r"sentiment analysis", r"word cloud",
        r"text analysis", r"keywords in reviews", r"review text"
    ]
    UNSUPPORTED_ML_PATTERNS = [
        r"predict", r"forecast next year", r"machine learning", r"train a model",
        r"causal inference", r"regression model"
    ]
    UNSUPPORTED_WRITE_PATTERNS = [
        r"drop table", r"delete from", r"update ", r"insert into", r"alter table",
        r"create table", r"attach ", r"pragma"
    ]

    @classmethod
    def plan(cls, query_text: str) -> RoutingDecision:
        """
        Evaluates query text and decides whether to route to:
        - One of the 6 existing deterministic tools
        - Controlled Semantic Analytics Engine (SemanticQuery IR)
        - Deterministic refusal
        """
        text_lower = query_text.lower().strip()

        # 1. Check Tier C: Unsupported NLP / ML / Write operations
        for pat in cls.UNSUPPORTED_WRITE_PATTERNS:
            if re.search(pat, text_lower):
                return RoutingDecision(
                    destination="refusal",
                    refusal_reason="That analysis isn't supported by PISTA's analytical security rules."
                )

        for pat in cls.UNSUPPORTED_NLP_PATTERNS:
            if re.search(pat, text_lower):
                return RoutingDecision(
                    destination="refusal",
                    refusal_reason="I don't currently have enough supported data operations to answer that reliably."
                )

        for pat in cls.UNSUPPORTED_ML_PATTERNS:
            if re.search(pat, text_lower):
                return RoutingDecision(
                    destination="refusal",
                    refusal_reason="I don't currently have enough supported data operations to answer that reliably."
                )

        # 2. Check Existing 6 MCP Tools
        # A: Order Trends (revenue/orders over time or state)
        if (
            "order trend" in text_lower or "revenue over time" in text_lower or "monthly revenue" in text_lower or 
            "orders over time" in text_lower or "revenue in " in text_lower or "revenue by month" in text_lower or
            "orders by month" in text_lower or "revenue in 20" in text_lower or "only sp" in text_lower or "only rj" in text_lower
        ) and "distance" not in text_lower and "repeat" not in text_lower:
            return RoutingDecision(
                destination="mcp_tool",
                tool_name="get_order_trends",
                tool_args={"metric": "revenue", "group_by": "month"}
            )

        # B: Product Category Performance
        if "category performance" in text_lower or "top product categories" in text_lower or "revenue by category" in text_lower:
            return RoutingDecision(
                destination="mcp_tool",
                tool_name="get_product_category_performance",
                tool_args={"metric": "revenue", "limit": 10}
            )

        # C: Seller Performance
        if "seller performance" in text_lower or "top sellers" in text_lower or "rockstar merchants" in text_lower:
            return RoutingDecision(
                destination="mcp_tool",
                tool_name="get_seller_performance",
                tool_args={"limit": 10}
            )

        # D: Review Analysis
        if ("review score distribution" in text_lower or "average review score by month" in text_lower or "customer review breakdown" in text_lower) and "freight" not in text_lower:
            return RoutingDecision(
                destination="mcp_tool",
                tool_name="get_customer_review_analysis",
                tool_args={}
            )

        # E: Payment Breakdown
        if "payment method" in text_lower or "payment breakdown" in text_lower or "installments breakdown" in text_lower:
            return RoutingDecision(
                destination="mcp_tool",
                tool_name="get_payment_breakdown",
                tool_args={}
            )

        # F: Delivery Performance
        if "delivery performance" in text_lower or "delivery delay" in text_lower or "estimated vs actual delivery" in text_lower:
            return RoutingDecision(
                destination="mcp_tool",
                tool_name="get_delivery_performance",
                tool_args={}
            )

        # 3. Controlled Semantic Analytics Engine (Tier A & Tier B capabilities)

        # Cohort / Repeat Purchase
        if "repeat" in text_lower or "repurchase" in text_lower or "cohort" in text_lower or "purchased again" in text_lower:
            days = 90
            m = re.search(r"(\d+)\s*days?", text_lower)
            if m:
                days = int(m.group(1))
            return RoutingDecision(
                destination="semantic_query",
                semantic_query=SemanticQuery(cohort_period_days=days)
            )

        # Customer Order Ranking / Most Orders
        if "customers placed the most orders" in text_lower or "top customers" in text_lower or "customer order ranking" in text_lower:
            return RoutingDecision(
                destination="semantic_query",
                semantic_query=SemanticQuery(
                    dimensions=["customer_unique_id"],
                    metrics=[SemanticMetric.ORDER_COUNT, SemanticMetric.REVENUE],
                    order_by=[SemanticOrderBy(field="order_count", direction=OrderDirection.DESC)],
                    limit=10
                )
            )

        # Geospatial: Customer-to-seller distance
        if "distance" in text_lower or "customer-to-seller" in text_lower or "geospatial" in text_lower:
            return RoutingDecision(
                destination="semantic_query",
                semantic_query=SemanticQuery(
                    calculate_distance=True,
                    dimensions=["customer_state"],
                    limit=10
                )
            )

        # Freight vs Review correlation / freight cost vs review
        if "freight" in text_lower and ("review" in text_lower or "score" in text_lower):
            return RoutingDecision(
                destination="semantic_query",
                semantic_query=SemanticQuery(
                    dimensions=["customer_state"],
                    metrics=[SemanticMetric.AVERAGE_FREIGHT, SemanticMetric.AVERAGE_REVIEW_SCORE],
                    order_by=[SemanticOrderBy(field="average_freight", direction=OrderDirection.DESC)],
                    limit=10
                )
            )

        # Product physical weight / logistics correlation
        if "weight" in text_lower and "freight" in text_lower:
            return RoutingDecision(
                destination="semantic_query",
                semantic_query=SemanticQuery(
                    dimensions=["category"],
                    metrics=[SemanticMetric.AVERAGE_FREIGHT, SemanticMetric.REVENUE],
                    order_by=[SemanticOrderBy(field="revenue", direction=OrderDirection.DESC)],
                    limit=10
                )
            )

        # Payment vs Order behavior
        if "installment" in text_lower and ("order value" in text_lower or "revenue" in text_lower or "ticket" in text_lower):
            return RoutingDecision(
                destination="semantic_query",
                semantic_query=SemanticQuery(
                    dimensions=["payment_type"],
                    metrics=[SemanticMetric.TOTAL_PAYMENT_VALUE, SemanticMetric.ORDER_COUNT, SemanticMetric.AVERAGE_TICKET],
                    order_by=[SemanticOrderBy(field="total_payment_value", direction=OrderDirection.DESC)],
                    limit=10
                )
            )

        # Multi-dimensional: Revenue by state and category
        if "state" in text_lower and "category" in text_lower:
            return RoutingDecision(
                destination="semantic_query",
                semantic_query=SemanticQuery(
                    dimensions=["customer_state", "category"],
                    metrics=[SemanticMetric.REVENUE, SemanticMetric.ORDER_COUNT],
                    order_by=[SemanticOrderBy(field="revenue", direction=OrderDirection.DESC)],
                    limit=20
                )
            )

        # State-level Average Ticket / Order values
        if "average ticket" in text_lower or "ticket size" in text_lower:
            return RoutingDecision(
                destination="semantic_query",
                semantic_query=SemanticQuery(
                    dimensions=["customer_state"],
                    metrics=[SemanticMetric.AVERAGE_TICKET, SemanticMetric.REVENUE, SemanticMetric.ORDER_COUNT],
                    order_by=[SemanticOrderBy(field="average_ticket", direction=OrderDirection.DESC)],
                    limit=10
                )
            )

        # If the request matches standard 6 tools or is an unhandled follow-up, pass to standard tools
        return RoutingDecision(
            destination="mcp_tool"
        )
