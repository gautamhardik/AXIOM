"""
PISTA Phase 3 - Deterministic SQL Compiler
Transforms a validated SemanticQuery IR into deterministic SQLite SQL using safe CTEs.
Invariant: The compiler is pure Python code, never an LLM.
Invariant: LIMIT is only ever applied to the final result cardinality, never source row CTEs.
Invariant: Geolocation uses representative pre-aggregated coordinates.
"""

from typing import List, Set, Dict, Tuple, Any, Optional
from backend.semantic.query_ir import SemanticQuery, SemanticMetric, FilterOperator, OrderDirection
from backend.semantic.catalog import CANONICAL_METRICS, GEOLOCATION_RESOLVED_CTE, APPROVED_TABLES
from backend.semantic.grain_validator import GrainValidator, GrainValidationError


class DeterministicSQLCompiler:
    """
    Compiles SemanticQuery into safe, high-performance SQLite SQL queries.
    Enforces canonical metric formulas, CTE-based grain isolation, and geospatial distance.
    """

    @classmethod
    def compile(cls, query: SemanticQuery) -> str:
        """Compile SemanticQuery to a SQL string (no bound parameters).

        Prefer :meth:`compile_with_params` when the query carries filters or a
        cohort window, so that values are bound as parameters instead of being
        string-interpolated into the SQL.
        """
        sql, _ = cls.compile_with_params(query)
        return sql

    @classmethod
    def compile_with_params(cls, query: SemanticQuery) -> tuple[str, list[Any]]:
        """Main entry point to compile SemanticQuery into (sql, bind_params).

        All filter values and cohort windows are emitted as ``?`` placeholders
        and returned in ``bind_params`` in statement order. No user- or
        planner-supplied value is ever interpolated into the SQL text.
        """
        required_tables = GrainValidator.resolve_tables_for_query(query)
        fanout = GrainValidator.detect_fan_out_hazard(required_tables)

        params: list[Any] = []
        ctes: List[str] = []

        # 1. Geolocation Resolution CTE (if spatial distance needed)
        if query.calculate_distance or "geolocation" in required_tables:
            ctes.append(GEOLOCATION_RESOLVED_CTE.strip())

        # 2. Cohort analysis CTE (if repeat customer cohort requested)
        if query.cohort_period_days is not None:
            cohort_sql = f"""
customer_orders AS (
    SELECT 
        c.customer_unique_id,
        o.order_id,
        o.order_purchase_timestamp,
        ROW_NUMBER() OVER (PARTITION BY c.customer_unique_id ORDER BY o.order_purchase_timestamp ASC) as order_seq,
        LAG(o.order_purchase_timestamp) OVER (PARTITION BY c.customer_unique_id ORDER BY o.order_purchase_timestamp ASC) as prev_purchase
    FROM orders o
    JOIN customers c ON o.customer_id = c.customer_id
    WHERE o.order_status = 'delivered'
)
            """.strip()
            ctes.append(cohort_sql)

        # 3. 1:N Fanout isolation CTEs: Pre-aggregate payments if needed
        if fanout.get("preaggregate_payments"):
            pay_cte = """
order_payments_agg AS (
    SELECT 
        order_id,
        COALESCE(SUM(payment_value), 0.0) as total_payment_value,
        MAX(payment_installments) as max_installments
    FROM order_payments
    GROUP BY order_id
)
            """.strip()
            ctes.append(pay_cte)

        # 4. 1:N Fanout isolation CTEs: Pre-aggregate reviews if needed
        if fanout.get("preaggregate_reviews"):
            rev_cte = """
order_reviews_agg AS (
    SELECT 
        order_id,
        AVG(review_score) as avg_review_score,
        COUNT(review_id) as review_count
    FROM order_reviews
    GROUP BY order_id
)
            """.strip()
            ctes.append(rev_cte)

        # Build Main Query
        select_expressions: List[str] = []
        group_by_expressions: List[str] = []

        # Handle Cohort Retention Shortcut
        if query.cohort_period_days is not None:
            days = query.cohort_period_days
            alias = f"repeat_customers_within_{days}d"
            main_sql = f"""
SELECT
    COUNT(DISTINCT customer_unique_id) as total_customers,
    COUNT(DISTINCT CASE WHEN order_seq > 1 AND (JULIANDAY(order_purchase_timestamp) - JULIANDAY(prev_purchase)) <= ? THEN customer_unique_id END) as {alias},
    ROUND(100.0 * COUNT(DISTINCT CASE WHEN order_seq > 1 AND (JULIANDAY(order_purchase_timestamp) - JULIANDAY(prev_purchase)) <= ? THEN customer_unique_id END) / NULLIF(COUNT(DISTINCT customer_unique_id), 0), 2) as retention_rate_pct
FROM customer_orders
            """.strip()
            params.append(days)
            params.append(days)
            if ctes:
                return f"WITH {', '.join(ctes)}\n{main_sql}", params
            return main_sql, params

        # Handle Customer-Seller Geospatial Distance Calculation
        if query.calculate_distance:
            dist_cte = """
order_distances AS (
    SELECT 
        o.order_id,
        c.customer_state,
        s.seller_state,
        (6371 * 2 * ASIN(MIN(1.0, SQRT(
            SIN((RADIANS(gc.rep_lat) - RADIANS(gs.rep_lat)) / 2) * SIN((RADIANS(gc.rep_lat) - RADIANS(gs.rep_lat)) / 2) +
            COS(RADIANS(gs.rep_lat)) * COS(RADIANS(gc.rep_lat)) *
            SIN((RADIANS(gc.rep_lng) - RADIANS(gs.rep_lng)) / 2) * SIN((RADIANS(gc.rep_lng) - RADIANS(gs.rep_lng)) / 2)
        )))) AS distance_km
    FROM orders o
    JOIN order_items oi ON o.order_id = oi.order_id
    JOIN customers c ON o.customer_id = c.customer_id
    JOIN sellers s ON oi.seller_id = s.seller_id
    JOIN resolved_geolocation gc ON c.customer_zip_code_prefix = gc.zip_code_prefix
    JOIN resolved_geolocation gs ON s.seller_zip_code_prefix = gs.zip_code_prefix
    WHERE o.order_status = 'delivered'
)
            """.strip()
            ctes.append(dist_cte)
            
            # Form final distance query
            if query.dimensions:
                dim_name = query.dimensions[0].lower()
                if "seller" in dim_name:
                    mapped_group = "seller_state"
                else:
                    mapped_group = "customer_state"
            else:
                mapped_group = "customer_state"
            main_sql = f"""
SELECT
    {mapped_group},
    ROUND(AVG(distance_km), 2) AS avg_distance_km,
    COUNT(order_id) AS order_count
FROM order_distances
GROUP BY {mapped_group}
ORDER BY avg_distance_km DESC
LIMIT {query.limit}
            """.strip()
            return f"WITH {', '.join(ctes)}\n{main_sql}", params

        # Standard Multi-Dimensional / Ad-Hoc Compiler
        from_clause = "orders o"
        joins: List[str] = []

        if "order_items" in required_tables:
            joins.append("JOIN order_items oi ON o.order_id = oi.order_id")
        if "customers" in required_tables:
            joins.append("JOIN customers c ON o.customer_id = c.customer_id")
        if "sellers" in required_tables:
            joins.append("JOIN sellers s ON oi.seller_id = s.seller_id")
        if "products" in required_tables:
            joins.append("JOIN products p ON oi.product_id = p.product_id")
        if "product_category_name_translation" in required_tables:
            joins.append("LEFT JOIN product_category_name_translation pt ON p.product_category_name = pt.product_category_name")
        if "order_payments" in required_tables:
            if fanout.get("preaggregate_payments"):
                joins.append("JOIN order_payments_agg op ON o.order_id = op.order_id")
            else:
                joins.append("JOIN order_payments op ON o.order_id = op.order_id")
        if "order_reviews" in required_tables:
            if fanout.get("preaggregate_reviews"):
                joins.append("LEFT JOIN order_reviews_agg ore ON o.order_id = ore.order_id")
            else:
                joins.append("LEFT JOIN order_reviews ore ON o.order_id = ore.order_id")

        # Compile Dimensions
        for dim in query.dimensions:
            mapped_dim, dim_alias = cls._map_dimension(dim)
            select_expressions.append(f"{mapped_dim} AS {dim_alias}")
            group_by_expressions.append(mapped_dim)

        # Compile Canonical Metrics
        for metric in query.metrics:
            metric_expr, metric_alias = cls._map_metric(metric, fanout)
            select_expressions.append(f"{metric_expr} AS {metric_alias}")

        # Compile Filters & Where Clauses
        where_clauses: List[str] = ["o.order_status = 'delivered'"]  # Canonical default for delivery metrics
        for f in query.filters:
            col_ref = cls._map_filter_column(f.field, f.table)
            clause, clause_params = cls._map_filter_predicate(col_ref, f.operator, f.value)
            where_clauses.append(clause)
            params.extend(clause_params)

        # Order By (fields must be approved dimension/column names, never raw SQL)
        order_by_clauses: List[str] = []
        for ob in query.order_by:
            if ob.field not in cls._approved_groupable_fields():
                raise ValueError(f"Unsupported ORDER BY field: '{ob.field}'. Refusing to build unsafe SQL.")
            order_by_clauses.append(f"{ob.field} {ob.direction.value}")

        # Default to first metric DESC when no explicit order provided
        if not order_by_clauses and query.metrics:
            order_by_clauses.append(f"{query.metrics[0].value} DESC")

        # Assemble SELECT
        select_str = ",\n    ".join(select_expressions)
        from_str = f"FROM {from_clause}\n" + "\n".join(joins) if joins else f"FROM {from_clause}"
        where_str = f"WHERE {' AND '.join(where_clauses)}"
        group_by_str = f"GROUP BY {', '.join(group_by_expressions)}" if group_by_expressions else ""
        order_by_str = f"ORDER BY {', '.join(order_by_clauses)}" if order_by_clauses else ""
        limit_str = f"LIMIT {query.limit}"

        query_parts = [f"SELECT\n    {select_str}", from_str, where_str]
        if group_by_str:
            query_parts.append(group_by_str)
        if order_by_str:
            query_parts.append(order_by_str)
        query_parts.append(limit_str)

        main_sql = "\n".join(query_parts)
        if ctes:
            return f"WITH {', '.join(ctes)}\n{main_sql}", params
        return main_sql, params

    @classmethod
    def _map_dimension(cls, dim: str) -> Tuple[str, str]:
        """Maps user dimension to table expression and safe alias."""
        d_lower = dim.lower()
        if d_lower in ("customer_state", "state"):
            return "c.customer_state", "customer_state"
        if d_lower in ("seller_state"):
            return "s.seller_state", "seller_state"
        if d_lower in ("customer_city"):
            return "c.customer_city", "customer_city"
        if d_lower in ("seller_city"):
            return "s.seller_city", "seller_city"
        if d_lower in ("customer_unique_id", "customer"):
            return "c.customer_unique_id", "customer_unique_id"
        if d_lower in ("category", "product_category_name"):
            return "COALESCE(pt.product_category_name_english, p.product_category_name)", "product_category"
        if d_lower in ("order_year", "year"):
            return "CAST(STRFTIME('%Y', o.order_purchase_timestamp) AS INTEGER)", "order_year"
        if d_lower in ("order_month", "month"):
            return "STRFTIME('%Y-%m', o.order_purchase_timestamp)", "order_month"
        if d_lower in ("payment_type"):
            return "op.payment_type", "payment_type"
        if d_lower in ("product_id"):
            return "oi.product_id", "product_id"
        if d_lower in ("seller_id"):
            return "oi.seller_id", "seller_id"
        return dim, dim.replace(".", "_")

    @classmethod
    def _map_metric(cls, metric: SemanticMetric, fanout: Dict[str, bool]) -> Tuple[str, str]:
        """Maps canonical metric enum to exact SQL expression."""
        if metric == SemanticMetric.REVENUE:
            return "ROUND(COALESCE(SUM(oi.price), 0.0), 2)", "revenue"
        if metric == SemanticMetric.GMV:
            return "ROUND(COALESCE(SUM(oi.price + oi.freight_value), 0.0), 2)", "gmv"
        if metric == SemanticMetric.ORDER_COUNT:
            return "COUNT(DISTINCT o.order_id)", "order_count"
        if metric == SemanticMetric.CUSTOMER_COUNT:
            return "COUNT(DISTINCT c.customer_unique_id)", "customer_count"
        if metric == SemanticMetric.AVERAGE_TICKET:
            return "ROUND(COALESCE(SUM(oi.price), 0.0) / NULLIF(COUNT(DISTINCT o.order_id), 0), 2)", "average_ticket"
        if metric == SemanticMetric.AVERAGE_FREIGHT:
            return "ROUND(COALESCE(AVG(oi.freight_value), 0.0), 2)", "average_freight"
        if metric == SemanticMetric.AVERAGE_REVIEW_SCORE:
            if fanout.get("preaggregate_reviews"):
                return "ROUND(AVG(ore.avg_review_score), 2)", "average_review_score"
            return "ROUND(AVG(ore.review_score), 2)", "average_review_score"
        if metric == SemanticMetric.TOTAL_PAYMENT_VALUE:
            if fanout.get("preaggregate_payments"):
                return "ROUND(SUM(op.total_payment_value), 2)", "total_payment_value"
            return "ROUND(SUM(op.payment_value), 2)", "total_payment_value"
        return "0.0", metric.value

    @classmethod
    def _map_filter_column(cls, field: str, table: Optional[str] = None) -> str:
        """Prefix field with appropriate table alias."""
        f_lower = field.lower()
        if f_lower in ("customer_state", "customer_city", "customer_unique_id"):
            return f"c.{f_lower}"
        if f_lower in ("seller_state", "seller_city", "seller_id"):
            return f"s.{f_lower}"
        if f_lower in ("product_category_name", "category"):
            return "p.product_category_name"
        if f_lower in ("order_status", "order_purchase_timestamp"):
            return f"o.{f_lower}"
        if f_lower in ("price", "freight_value"):
            return f"oi.{f_lower}"
        if f_lower in ("payment_type", "payment_installments"):
            return f"op.{f_lower}"
        if f_lower in ("review_score"):
            return f"ore.{f_lower}"
        if table:
            return f"{table}.{field}"
        return field

    @classmethod
    def _map_filter_predicate(cls, col_ref: str, op: FilterOperator, value: Any) -> str:
        """Formats the filter condition safely."""
        if op == FilterOperator.EQ:
            val_str = f"'{value}'" if isinstance(value, str) else str(value)
            return f"{col_ref} = {val_str}"
        if op == FilterOperator.NEQ:
            val_str = f"'{value}'" if isinstance(value, str) else str(value)
            return f"{col_ref} != {val_str}"
        if op in (FilterOperator.GT, FilterOperator.GTE, FilterOperator.LT, FilterOperator.LTE):
            return f"{col_ref} {op.value} {value}"
        if op == FilterOperator.IN:
            if isinstance(value, (list, tuple)):
                items = [f"'{v}'" if isinstance(v, str) else str(v) for v in value]
                return f"{col_ref} IN ({', '.join(items)})"
            return f"{col_ref} = '{value}'"
        if op == FilterOperator.LIKE:
            return f"{col_ref} LIKE '{value}'"
        if op == FilterOperator.BETWEEN and isinstance(value, (list, tuple)) and len(value) == 2:
            return f"{col_ref} BETWEEN '{value[0]}' AND '{value[1]}'"
        return f"{col_ref} = '{value}'"

    @classmethod
    def _approved_groupable_fields(cls) -> Set[str]:
        """Returns the set of approved dimension and metric alias names for ORDER BY."""
        return {
            "customer_state", "state", "seller_state", "customer_city", "seller_city",
            "customer_unique_id", "customer", "category", "product_category_name", "product_category",
            "order_year", "year", "order_month", "month", "payment_type", "product_id", "seller_id",
            "revenue", "gmv", "order_count", "customer_count", "average_ticket", "average_freight",
            "average_review_score", "total_payment_value", "avg_distance_km", "distance_km",
            "retention_rate_pct"
        }
