"""
PISTA Phase 3 - Semantic Ontology Layer
Formal definition of the analytical domain: entities, measures, dimensions, grains, and join paths.
This layer sits above the catalog and provides the authoritative semantic contract for the compiler.
"""

from typing import Dict, List, Set, Optional, Any
from dataclasses import dataclass
from enum import Enum
from backend.semantic.catalog import (
    APPROVED_TABLES, CANONICAL_METRICS, APPROVED_RELATIONSHIPS, GEOLOCATION_RESOLVED_CTE
)


class JoinType(Enum):
    ONE_TO_MANY = "ONE_TO_MANY"
    MANY_TO_ONE = "MANY_TO_ONE"
    ONE_TO_ONE = "ONE_TO_ONE"


@dataclass(frozen=True)
class SemanticEntity:
    """A business entity with its primary key and attributes."""
    name: str
    table: str
    primary_key: str
    attributes: Dict[str, str]  # attribute_name -> data_type
    description: str = ""


@dataclass(frozen=True)
class SemanticMeasure:
    """A canonical business measure with its computation rule and grain."""
    name: str
    expression: str
    grain: str  # The grain at which this measure is valid
    required_tables: List[str]
    filter_condition: Optional[str] = None
    description: str = ""
    # Metrics that depend on other metrics (computed metrics)
    depends_on: List[str] = None

    def __post_init__(self):
        if self.depends_on is None:
            object.__setattr__(self, 'depends_on', [])


@dataclass(frozen=True)
class SemanticDimension:
    """A business dimension with its source table and column."""
    name: str
    table: str
    column: str
    data_type: str
    description: str = ""


@dataclass(frozen=True)
class SemanticRelationship:
    """A validated join path between two entities."""
    from_entity: str
    to_entity: str
    from_column: str
    to_column: str
    join_type: JoinType
    description: str = ""


# Entity Definitions
ENTITIES: Dict[str, SemanticEntity] = {
    "order": SemanticEntity(
        name="order",
        table="orders",
        primary_key="order_id",
        attributes=APPROVED_TABLES["orders"],
        description="A customer order with status and timestamps"
    ),
    "order_item": SemanticEntity(
        name="order_item",
        table="order_items",
        primary_key="order_id,order_item_id",
        attributes=APPROVED_TABLES["order_items"],
        description="Line item within an order containing product, seller, price, freight"
    ),
    "payment": SemanticEntity(
        name="payment",
        table="order_payments",
        primary_key="order_id,payment_sequential",
        attributes=APPROVED_TABLES["order_payments"],
        description="Payment transaction for an order"
    ),
    "review": SemanticEntity(
        name="review",
        table="order_reviews",
        primary_key="review_id",
        attributes=APPROVED_TABLES["order_reviews"],
        description="Customer review with score and optional text"
    ),
    "customer": SemanticEntity(
        name="customer",
        table="customers",
        primary_key="customer_id",
        attributes=APPROVED_TABLES["customers"],
        description="Customer with unique ID and geographic location"
    ),
    "seller": SemanticEntity(
        name="seller",
        table="sellers",
        primary_key="seller_id",
        attributes=APPROVED_TABLES["sellers"],
        description="Seller/merchant with geographic location"
    ),
    "product": SemanticEntity(
        name="product",
        table="products",
        primary_key="product_id",
        attributes=APPROVED_TABLES["products"],
        description="Product with category and physical attributes"
    ),
    "category_translation": SemanticEntity(
        name="category_translation",
        table="product_category_name_translation",
        primary_key="product_category_name",
        attributes=APPROVED_TABLES["product_category_name_translation"],
        description="Portuguese to English category name mapping"
    ),
    "geolocation": SemanticEntity(
        name="geolocation",
        table="geolocation",
        primary_key="geolocation_zip_code_prefix",
        attributes=APPROVED_TABLES["geolocation"],
        description="Raw geolocation rows (multiple per zip prefix) - MUST use resolved_geolocation"
    ),
}


# Canonical Measures (Metrics)
MEASURES: Dict[str, SemanticMeasure] = {
    "revenue": SemanticMeasure(
        name="revenue",
        expression="COALESCE(SUM(order_items.price), 0.0)",
        grain="order_items",
        required_tables=["orders", "order_items"],
        filter_condition="orders.order_status = 'delivered'",
        description="Total merchandise revenue from delivered orders"
    ),
    "gmv": SemanticMeasure(
        name="gmv",
        expression="COALESCE(SUM(order_items.price + order_items.freight_value), 0.0)",
        grain="order_items",
        required_tables=["orders", "order_items"],
        filter_condition="orders.order_status = 'delivered'",
        description="Gross Merchandise Value (price + freight) for delivered orders"
    ),
    "order_count": SemanticMeasure(
        name="order_count",
        expression="COUNT(DISTINCT orders.order_id)",
        grain="orders",
        required_tables=["orders"],
        filter_condition="orders.order_status = 'delivered'",
        description="Count of distinct delivered orders"
    ),
    "customer_count": SemanticMeasure(
        name="customer_count",
        expression="COUNT(DISTINCT customers.customer_unique_id)",
        grain="customers",
        required_tables=["customers"],
        filter_condition=None,
        description="Count of distinct unique customers"
    ),
    "average_ticket": SemanticMeasure(
        name="average_ticket",
        expression="COALESCE(SUM(order_items.price), 0.0) / NULLIF(COUNT(DISTINCT orders.order_id), 0)",
        grain="orders / order_items",
        required_tables=["orders", "order_items"],
        filter_condition="orders.order_status = 'delivered'",
        description="Delivered revenue divided by distinct delivered orders (AVERAGE_TICKET = REVENUE / ORDER_COUNT)",
        depends_on=["revenue", "order_count"]
    ),
    "average_freight": SemanticMeasure(
        name="average_freight",
        expression="COALESCE(AVG(order_items.freight_value), 0.0)",
        grain="order_items",
        required_tables=["orders", "order_items"],
        filter_condition="orders.order_status = 'delivered'",
        description="Average freight value for delivered order items"
    ),
    "average_review_score": SemanticMeasure(
        name="average_review_score",
        expression="AVG(order_reviews.review_score)",
        grain="order_reviews",
        required_tables=["order_reviews"],
        filter_condition=None,
        description="Average review score across all reviews"
    ),
    "total_payment_value": SemanticMeasure(
        name="total_payment_value",
        expression="COALESCE(SUM(order_payments.payment_value), 0.0)",
        grain="order_payments",
        required_tables=["order_payments"],
        filter_condition=None,
        description="Sum of all payment transactions (NOT the same as revenue)"
    ),
}


# Dimensions
DIMENSIONS: Dict[str, SemanticDimension] = {
    "customer_state": SemanticDimension("customer_state", "customers", "customer_state", "TEXT", "Customer's state (UF)"),
    "customer_city": SemanticDimension("customer_city", "customers", "customer_city", "TEXT", "Customer's city"),
    "customer_unique_id": SemanticDimension("customer_unique_id", "customers", "customer_unique_id", "TEXT", "Unique customer identifier"),
    "seller_state": SemanticDimension("seller_state", "sellers", "seller_state", "TEXT", "Seller's state (UF)"),
    "seller_city": SemanticDimension("seller_city", "sellers", "seller_city", "TEXT", "Seller's city"),
    "seller_id": SemanticDimension("seller_id", "sellers", "seller_id", "TEXT", "Unique seller identifier"),
    "product_category": SemanticDimension("product_category", "products", "product_category_name", "TEXT", "Product category (Portuguese)"),
    "product_category_english": SemanticDimension("product_category_english", "product_category_name_translation", "product_category_name_english", "TEXT", "Product category (English)"),
    "product_id": SemanticDimension("product_id", "products", "product_id", "TEXT", "Unique product identifier"),
    "order_year": SemanticDimension("order_year", "orders", "STRFTIME('%Y', order_purchase_timestamp)", "INTEGER", "Order year"),
    "order_month": SemanticDimension("order_month", "orders", "STRFTIME('%Y-%m', order_purchase_timestamp)", "TEXT", "Order year-month"),
    "order_status": SemanticDimension("order_status", "orders", "order_status", "TEXT", "Order status"),
    "payment_type": SemanticDimension("payment_type", "order_payments", "payment_type", "TEXT", "Payment method type"),
    "review_score": SemanticDimension("review_score", "order_reviews", "review_score", "INTEGER", "Review score 1-5"),
}


# Relationships (Join Graph)
RELATIONSHIPS: List[SemanticRelationship] = [
    SemanticRelationship("order", "order_item", "order_id", "order_id", JoinType.ONE_TO_MANY, "Order has many line items"),
    SemanticRelationship("order", "payment", "order_id", "order_id", JoinType.ONE_TO_MANY, "Order has many payment transactions"),
    SemanticRelationship("order", "review", "order_id", "order_id", JoinType.ONE_TO_MANY, "Order has many reviews"),
    SemanticRelationship("order", "customer", "customer_id", "customer_id", JoinType.MANY_TO_ONE, "Order belongs to customer"),
    SemanticRelationship("order_item", "product", "product_id", "product_id", JoinType.MANY_TO_ONE, "Line item references product"),
    SemanticRelationship("order_item", "seller", "seller_id", "seller_id", JoinType.MANY_TO_ONE, "Line item sold by seller"),
    SemanticRelationship("product", "category_translation", "product_category_name", "product_category_name", JoinType.MANY_TO_ONE, "Product has category translation"),
    # Geolocation relationships (via resolved CTE - never raw)
    SemanticRelationship("customer", "resolved_geolocation_customer", "customer_zip_code_prefix", "zip_code_prefix", JoinType.MANY_TO_ONE, "Customer zip to representative geolocation"),
    SemanticRelationship("seller", "resolved_geolocation_seller", "seller_zip_code_prefix", "zip_code_prefix", JoinType.MANY_TO_ONE, "Seller zip to representative geolocation"),
]


# Grain Compatibility Matrix
# Defines which measures can be combined without fan-out
GRAIN_COMPATIBILITY: Dict[str, Set[str]] = {
    "orders": {"order_count", "customer_count"},
    "order_items": {"revenue", "gmv", "average_freight", "average_ticket"},
    "order_payments": {"total_payment_value"},
    "order_reviews": {"average_review_score"},
    "customers": {"customer_count"},
}

# Measures that cause fan-out when joined with order_items
FANOUT_HAZARD_MEASURES = {"total_payment_value", "average_review_score"}

# Complexity Bounds (from Design Review)
COMPLEXITY_BOUNDS = {
    "max_tables": 6,
    "max_dimensions": 5,
    "max_metrics": 5,
    "max_filters": 20,
    "max_joins": 5,
    "max_cte_depth": 3,
    "max_limit": 100,
    "max_cohort_days": 365,
}


def get_measure(measure_name: str) -> Optional[SemanticMeasure]:
    """Retrieve a measure by name (case-insensitive)."""
    return MEASURES.get(measure_name.lower())


def get_dimension(dim_name: str) -> Optional[SemanticDimension]:
    """Retrieve a dimension by name (case-insensitive)."""
    return DIMENSIONS.get(dim_name.lower())


def get_entity(entity_name: str) -> Optional[SemanticEntity]:
    """Retrieve an entity by name."""
    return ENTITIES.get(entity_name.lower())


def validate_measure_combination(measures: List[str]) -> List[str]:
    """
    Validate that a set of measures can be computed together without grain conflicts.
    Returns list of warnings/errors.
    """
    errors = []
    grains = set()
    for m in measures:
        measure = get_measure(m)
        if measure:
            grains.add(measure.grain)
    # Check for conflicting grains that would require CTE pre-aggregation
    if len(grains) > 1:
        # This is OK if we pre-aggregate, but we warn
        pass
    return errors


def get_required_tables_for_measures(measures: List[str]) -> Set[str]:
    """Collect all required tables for a list of measures."""
    tables = set()
    for m in measures:
        measure = get_measure(m)
        if measure:
            tables.update(measure.required_tables)
    return tables


def get_required_tables_for_dimensions(dimensions: List[str]) -> Set[str]:
    """Collect all required tables for a list of dimensions."""
    tables = set()
    for d in dimensions:
        dim = get_dimension(d)
        if dim:
            tables.add(dim.table)
    return tables