import sqlite3
import pandas as pd
import numpy as np
import logging
from backend.core.config import settings

logger = logging.getLogger(__name__)

class StatisticalSandbox:
    """
    In-memory sandboxed analytical computing engine.
    Executes ad-hoc statistical operations (correlations, quantiles,
    cross-tabulations, and ratio analyses) directly against Olist data.
    """

    @classmethod
    def _get_connection(cls):
        uri = f"file:{settings.DB_PATH}?mode=ro"
        conn = sqlite3.connect(uri, uri=True, timeout=5.0)
        conn.execute("PRAGMA temp_store = MEMORY;")
        conn.execute("PRAGMA cache_size = -64000;")
        return conn

    @classmethod
    def analyze(cls, analysis_type: str, dimension_x: str, dimension_y: str = None, category: str = None, state: str = None) -> list[dict]:
        """
        Executes sandboxed pandas-driven statistical modeling.
        """
        dim_x = dimension_x.lower().strip()
        dim_y = dimension_y.lower().strip() if dimension_y else None
        
        # 1. Pearson Correlation Analysis
        if analysis_type == "correlation":
            sql = """
                SELECT 
                    oi.price, 
                    oi.freight_value,
                    (julianday(o.order_delivered_customer_date) - julianday(o.order_purchase_timestamp)) AS delivery_days,
                    r.review_score
                FROM orders o
                JOIN order_items oi ON o.order_id = oi.order_id
                LEFT JOIN (
                    SELECT order_id, AVG(review_score) as review_score
                    FROM order_reviews
                    GROUP BY order_id
                ) r ON o.order_id = r.order_id
                WHERE o.order_status = 'delivered'
                  AND o.order_delivered_customer_date IS NOT NULL
                LIMIT 20000;
            """
            with cls._get_connection() as conn:
                df = pd.read_sql_query(sql, conn)

            col_map = {
                "price": "price",
                "freight": "freight_value",
                "freight_value": "freight_value",
                "delivery_days": "delivery_days",
                "delay": "delivery_days",
                "delivery": "delivery_days",
                "review": "review_score",
                "rating": "review_score",
                "review_score": "review_score"
            }
            c1 = col_map.get(dim_x, "freight_value")
            c2 = col_map.get(dim_y, "review_score") if dim_y else "review_score"

            valid_df = df[[c1, c2]].dropna()
            r_val = float(valid_df[c1].corr(valid_df[c2]))
            
            return [{
                "dimension_x": c1,
                "dimension_y": c2,
                "pearson_correlation": round(r_val, 4),
                "sample_size": len(valid_df),
                "relationship": "positive" if r_val > 0.05 else ("negative" if r_val < -0.05 else "weak_neutral")
            }]

        # 2. Percentile Distribution Analysis
        elif analysis_type == "percentiles":
            metric_col = "oi.price"
            if "freight" in dim_x:
                metric_col = "oi.freight_value"
            elif "delivery" in dim_x or "delay" in dim_x or "transit" in dim_x:
                metric_col = "(julianday(o.order_delivered_customer_date) - julianday(o.order_purchase_timestamp))"
            elif "review" in dim_x or "rating" in dim_x:
                metric_col = "r.review_score"

            sql = f"""
                SELECT {metric_col} as metric_val
                FROM orders o
                JOIN order_items oi ON o.order_id = oi.order_id
                LEFT JOIN (
                    SELECT order_id, AVG(review_score) as review_score
                    FROM order_reviews
                    GROUP BY order_id
                ) r ON o.order_id = r.order_id
                WHERE o.order_status = 'delivered'
                  AND {metric_col} IS NOT NULL
                LIMIT 25000;
            """
            with cls._get_connection() as conn:
                df = pd.read_sql_query(sql, conn)

            s = df['metric_val'].dropna()
            quantiles = s.quantile([0.1, 0.25, 0.5, 0.75, 0.9, 0.99]).to_dict()

            return [{
                "metric": dim_x,
                "mean": round(float(s.mean()), 2),
                "std": round(float(s.std()), 2),
                "p10": round(float(quantiles.get(0.1, 0)), 2),
                "p25": round(float(quantiles.get(0.25, 0)), 2),
                "p50_median": round(float(quantiles.get(0.5, 0)), 2),
                "p75": round(float(quantiles.get(0.75, 0)), 2),
                "p90": round(float(quantiles.get(0.9, 0)), 2),
                "p99": round(float(quantiles.get(0.99, 0)), 2),
                "sample_count": len(s)
            }]

        # 3. Freight Ratio Analysis (Freight as % of Product Price by Category/State)
        elif analysis_type in ["freight_ratio", "cross_tabulation"]:
            sql = """
                SELECT 
                    COALESCE(t.product_category_name_english, p.product_category_name, 'unknown') as category,
                    c.customer_state as state,
                    ROUND(AVG(oi.freight_value), 2) as avg_freight,
                    ROUND(AVG(oi.price), 2) as avg_price,
                    ROUND(AVG(oi.freight_value / MAX(oi.price, 1.0)) * 100.0, 2) as freight_to_price_pct,
                    COUNT(oi.order_id) as sample_orders
                FROM orders o
                JOIN order_items oi ON o.order_id = oi.order_id
                JOIN products p ON oi.product_id = p.product_id
                LEFT JOIN product_category_name_translation t ON p.product_category_name = t.product_category_name
                JOIN customers c ON o.customer_id = c.customer_id
                WHERE o.order_status = 'delivered'
                GROUP BY category, state
                HAVING sample_orders >= 50
                ORDER BY freight_to_price_pct DESC
                LIMIT 15;
            """
            with cls._get_connection() as conn:
                df = pd.read_sql_query(sql, conn)

            return df.to_dict(orient="records")

        return []
