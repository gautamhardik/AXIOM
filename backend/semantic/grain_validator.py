"""
PISTA Phase 3 - Grain Validator
Validates relationships, detects 1:N fan-out hazards, and produces isolated CTE pre-aggregation specs.
"""

from typing import List, Set, Dict, Tuple
from backend.semantic.catalog import APPROVED_TABLES, APPROVED_RELATIONSHIPS, CANONICAL_METRICS
from backend.semantic.query_ir import SemanticQuery, SemanticMetric


class GrainValidationError(Exception):
    """Raised when query requests an unapproved or geometrically incompatible join."""
    pass


class GrainValidator:
    """
    Validates the tables, columns, and relationships involved in a SemanticQuery.
    Identifies 1:N fan-out hazards between sibling branches (e.g. order_items vs order_payments)
    and dictates pre-aggregation CTE structures so that rows are never multiplied.
    """

    @classmethod
    def resolve_tables_for_query(cls, query: SemanticQuery) -> Set[str]:
        """Determine all required base tables for metrics, dimensions, and filters."""
        required_tables: Set[str] = set()

        # Collect from metrics
        for m in query.metrics:
            metric_def = CANONICAL_METRICS.get(m.value)
            if metric_def:
                required_tables.update(metric_def.get("required_tables", []))

        # Collect from dimensions
        for dim in query.dimensions:
            tbl = cls._find_table_for_field(dim)
            if tbl:
                required_tables.add(tbl)

        # Collect from filters
        for f in query.filters:
            if f.table and f.table in APPROVED_TABLES:
                required_tables.add(f.table)
            else:
                tbl = cls._find_table_for_field(f.field)
                if tbl:
                    required_tables.add(tbl)

        # Spatial distance requires customers, sellers, and geolocation resolution
        if query.calculate_distance:
            required_tables.update(["orders", "order_items", "customers", "sellers", "geolocation"])

        # Repeat purchase cohort requires orders and customers
        if query.cohort_period_days is not None:
            required_tables.update(["orders", "customers"])

        # Table count bound from Design Review
        if len(required_tables) > 6:
            raise GrainValidationError(f"Query requires {len(required_tables)} source tables, exceeding maximum limit of 6.")

        return required_tables

    @classmethod
    def _find_table_for_field(cls, field_name: str) -> str:
        """Find the table for a given field name or canonical alias."""
        # Check if table.field syntax
        if "." in field_name:
            tbl, col = field_name.split(".", 1)
            if tbl in APPROVED_TABLES and col in APPROVED_TABLES[tbl]:
                return tbl

        # Special derived expressions
        field_lower = field_name.lower()
        if field_lower in ("order_year", "order_month", "order_date", "purchase_date"):
            return "orders"
        if field_lower in ("seller_state", "seller_city"):
            return "sellers"
        if field_lower in ("customer_state", "customer_city", "customer_unique_id"):
            return "customers"
        if field_lower in ("product_category_name", "product_category_name_english"):
            return "products"
        if field_lower in ("product_weight_g", "product_length_cm"):
            return "products"
        if field_lower in ("payment_type", "payment_installments"):
            return "order_payments"
        if field_lower in ("review_score"):
            return "order_reviews"
        if field_lower in ("price", "freight_value"):
            return "order_items"

        # Search schema
        for tbl, cols in APPROVED_TABLES.items():
            if field_name in cols:
                return tbl

        return ""

    @classmethod
    def detect_fan_out_hazard(cls, required_tables: Set[str]) -> Dict[str, bool]:
        """
        Detects if querying multiple 1:N branches of orders simultaneously
        (e.g., order_items AND order_payments, or order_items AND order_reviews)
        would cause a Cartesian fan-out explosion without CTE isolation.
        """
        has_items = "order_items" in required_tables
        has_payments = "order_payments" in required_tables
        has_reviews = "order_reviews" in required_tables

        hazards = {
            "preaggregate_payments": has_payments and (has_items or has_reviews),
            "preaggregate_reviews": has_reviews and (has_items or has_payments),
            "preaggregate_items": has_items and (has_payments or has_reviews)
        }
        return hazards
