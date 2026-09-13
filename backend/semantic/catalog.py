"""
PISTA Phase 3 - Semantic Catalog & Business Ontology
Defines approved tables, columns, data types, canonical business metric rules,
and the approved relationship graph with grain-aware rules and representative geolocation resolution.
"""

from typing import Dict, List, Set, Optional

# Approved Whitelisted Tables and their known schema
APPROVED_TABLES: Dict[str, Dict[str, str]] = {
    "orders": {
        "order_id": "TEXT",
        "customer_id": "TEXT",
        "order_status": "TEXT",
        "order_purchase_timestamp": "TIMESTAMP",
        "order_approved_at": "TIMESTAMP",
        "order_delivered_carrier_date": "TIMESTAMP",
        "order_delivered_customer_date": "TIMESTAMP",
        "order_estimated_delivery_date": "TIMESTAMP",
    },
    "order_items": {
        "order_id": "TEXT",
        "order_item_id": "INTEGER",
        "product_id": "TEXT",
        "seller_id": "TEXT",
        "shipping_limit_date": "TIMESTAMP",
        "price": "REAL",
        "freight_value": "REAL",
    },
    "order_payments": {
        "order_id": "TEXT",
        "payment_sequential": "INTEGER",
        "payment_type": "TEXT",
        "payment_installments": "INTEGER",
        "payment_value": "REAL",
    },
    "order_reviews": {
        "review_id": "TEXT",
        "order_id": "TEXT",
        "review_score": "INTEGER",
        "review_comment_title": "TEXT",
        "review_comment_message": "TEXT",
        "review_creation_date": "TIMESTAMP",
        "review_answer_timestamp": "TIMESTAMP",
    },
    "customers": {
        "customer_id": "TEXT",
        "customer_unique_id": "TEXT",
        "customer_zip_code_prefix": "INTEGER",
        "customer_city": "TEXT",
        "customer_state": "TEXT",
    },
    "sellers": {
        "seller_id": "TEXT",
        "seller_zip_code_prefix": "INTEGER",
        "seller_city": "TEXT",
        "seller_state": "TEXT",
    },
    "products": {
        "product_id": "TEXT",
        "product_category_name": "TEXT",
        "product_name_lenght": "INTEGER",
        "product_description_lenght": "INTEGER",
        "product_photos_qty": "INTEGER",
        "product_weight_g": "REAL",
        "product_length_cm": "REAL",
        "product_height_cm": "REAL",
        "product_width_cm": "REAL",
    },
    "product_category_name_translation": {
        "product_category_name": "TEXT",
        "product_category_name_english": "TEXT",
    },
    "geolocation": {
        "geolocation_zip_code_prefix": "INTEGER",
        "geolocation_lat": "REAL",
        "geolocation_lng": "REAL",
        "geolocation_city": "TEXT",
        "geolocation_state": "TEXT",
    },
    "geolocation_centroids": {
        "geolocation_zip_code_prefix": "INTEGER",
        "geolocation_lat": "REAL",
        "geolocation_lng": "REAL",
        "geolocation_city": "TEXT",
        "geolocation_state": "TEXT",
    }
}

# Canonical Business Metric Definitions & Grain Rules
# REVENUE: SUM(order_items.price) for orders.order_status = 'delivered'
# GMV: SUM(order_items.price + order_items.freight_value) for orders.order_status = 'delivered'
# ORDER_COUNT: COUNT(DISTINCT orders.order_id) for orders.order_status = 'delivered'
# CUSTOMER_COUNT: COUNT(DISTINCT customers.customer_unique_id)
# AVERAGE_TICKET: REVENUE / NULLIF(ORDER_COUNT, 0)
# AVERAGE_FREIGHT: AVG(order_items.freight_value) for orders.order_status = 'delivered'
# AVERAGE_REVIEW_SCORE: AVG(order_reviews.review_score)

CANONICAL_METRICS: Dict[str, Dict[str, str]] = {
    "revenue": {
        "name": "revenue",
        "description": "Total merchandise revenue from delivered orders",
        "expression": "COALESCE(SUM(order_items.price), 0.0)",
        "required_tables": ["orders", "order_items"],
        "filter": "orders.order_status = 'delivered'",
        "grain": "order_items"
    },
    "gmv": {
        "name": "gmv",
        "description": "Gross Merchandise Value (price + freight) for delivered orders",
        "expression": "COALESCE(SUM(order_items.price + order_items.freight_value), 0.0)",
        "required_tables": ["orders", "order_items"],
        "filter": "orders.order_status = 'delivered'",
        "grain": "order_items"
    },
    "order_count": {
        "name": "order_count",
        "description": "Count of distinct delivered orders",
        "expression": "COUNT(DISTINCT orders.order_id)",
        "required_tables": ["orders"],
        "filter": "orders.order_status = 'delivered'",
        "grain": "orders"
    },
    "customer_count": {
        "name": "customer_count",
        "description": "Count of distinct unique customers",
        "expression": "COUNT(DISTINCT customers.customer_unique_id)",
        "required_tables": ["customers"],
        "filter": None,
        "grain": "customers"
    },
    "average_ticket": {
        "name": "average_ticket",
        "description": "Delivered revenue divided by distinct delivered orders",
        "expression": "COALESCE(SUM(order_items.price), 0.0) / NULLIF(COUNT(DISTINCT orders.order_id), 0)",
        "required_tables": ["orders", "order_items"],
        "filter": "orders.order_status = 'delivered'",
        "grain": "orders / order_items"
    },
    "average_freight": {
        "name": "average_freight",
        "description": "Average freight value for delivered order items",
        "expression": "COALESCE(AVG(order_items.freight_value), 0.0)",
        "required_tables": ["orders", "order_items"],
        "filter": "orders.order_status = 'delivered'",
        "grain": "order_items"
    },
    "average_review_score": {
        "name": "average_review_score",
        "description": "Average review score",
        "expression": "AVG(order_reviews.review_score)",
        "required_tables": ["order_reviews"],
        "filter": None,
        "grain": "order_reviews"
    },
    "total_payment_value": {
        "name": "total_payment_value",
        "description": "Sum of all payment transactions",
        "expression": "COALESCE(SUM(order_payments.payment_value), 0.0)",
        "required_tables": ["order_payments"],
        "filter": None,
        "grain": "order_payments"
    }
}

# Approved Relationships Graph: Directed Edges
APPROVED_RELATIONSHIPS = [
    {
        "from": "orders",
        "to": "order_items",
        "on": "orders.order_id = order_items.order_id",
        "type": "ONE_TO_MANY"
    },
    {
        "from": "orders",
        "to": "order_payments",
        "on": "orders.order_id = order_payments.order_id",
        "type": "ONE_TO_MANY"
    },
    {
        "from": "orders",
        "to": "order_reviews",
        "on": "orders.order_id = order_reviews.order_id",
        "type": "ONE_TO_MANY"
    },
    {
        "from": "orders",
        "to": "customers",
        "on": "orders.customer_id = customers.customer_id",
        "type": "MANY_TO_ONE"
    },
    {
        "from": "order_items",
        "to": "products",
        "on": "order_items.product_id = products.product_id",
        "type": "MANY_TO_ONE"
    },
    {
        "from": "order_items",
        "to": "sellers",
        "on": "order_items.seller_id = sellers.seller_id",
        "type": "MANY_TO_ONE"
    },
    {
        "from": "products",
        "to": "product_category_name_translation",
        "on": "products.product_category_name = product_category_name_translation.product_category_name",
        "type": "MANY_TO_ONE"
    },
    # CRITICAL INVARIANT: Geolocation is NEVER joined raw.
    # It must always join via the deterministic resolved coordinate CTE: resolved_geolocation
    {
        "from": "customers",
        "to": "resolved_geolocation_customer",
        "on": "customers.customer_zip_code_prefix = resolved_geolocation_customer.zip_code_prefix",
        "type": "MANY_TO_ONE"
    },
    {
        "from": "sellers",
        "to": "resolved_geolocation_seller",
        "on": "sellers.seller_zip_code_prefix = resolved_geolocation_seller.zip_code_prefix",
        "type": "MANY_TO_ONE"
    }
]

# CTE Definition for Geolocation Representative Coordinates (Backed by Pre-Aggregated Centroids)
GEOLOCATION_RESOLVED_CTE = """
resolved_geolocation AS (
    SELECT 
        geolocation_zip_code_prefix AS zip_code_prefix,
        geolocation_lat AS rep_lat,
        geolocation_lng AS rep_lng,
        geolocation_city AS rep_city,
        geolocation_state AS rep_state
    FROM geolocation_centroids
)
"""

def is_column_valid(table: str, column: str) -> bool:
    """Check if table and column exist in the approved semantic catalog."""
    if table not in APPROVED_TABLES:
        return False
    return column in APPROVED_TABLES[table]

def get_table_for_column(column: str, candidate_tables: List[str]) -> Optional[str]:
    """Find which candidate table possesses the column."""
    for tbl in candidate_tables:
        if is_column_valid(tbl, column):
            return tbl
    return None
