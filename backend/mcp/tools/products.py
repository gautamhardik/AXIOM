import json
import logging
from backend.db.connection import get_connection

logger = logging.getLogger(__name__)

def execute(arguments: dict) -> str:
    """
    Executes get_product_category_performance tool.
    Input arguments: limit, sort_by, sort_order, categories
    """
    limit = arguments.get("limit", 10)
    sort_by = arguments.get("sort_by", "revenue")
    sort_order = arguments.get("sort_order", "desc").upper()
    categories = arguments.get("categories", [])
    
    if sort_order not in ("ASC", "DESC"):
        sort_order = "DESC"
        
    valid_sorts = {"revenue", "volume", "items", "rating", "freight"}
    if sort_by not in valid_sorts:
        sort_by = "revenue"

    query = """
    WITH delivered_items AS (
        SELECT oi.order_id, oi.product_id, oi.price, oi.freight_value
        FROM order_items oi
        JOIN orders o ON oi.order_id = o.order_id
        WHERE o.order_status = 'delivered'
    ),
    product_base AS (
        SELECT p.product_id, 
               COALESCE(t.product_category_name_english, p.product_category_name, 'unknown') as category
        FROM products p
        LEFT JOIN product_category_name_translation t ON p.product_category_name = t.product_category_name
    ),
    item_agg AS (
        SELECT pb.category,
               COUNT(DISTINCT di.order_id) as volume,
               COUNT(di.product_id) as items,
               SUM(di.price) as revenue,
               SUM(di.freight_value) as freight
        FROM delivered_items di
        JOIN product_base pb ON di.product_id = pb.product_id
        GROUP BY pb.category
    ),
    deduped_reviews AS (
        SELECT order_id, AVG(review_score) as order_review_score
        FROM order_reviews
        GROUP BY order_id
    ),
    review_base AS (
        SELECT DISTINCT r.order_id, pb.category, r.order_review_score as review_score
        FROM deduped_reviews r
        JOIN orders o ON r.order_id = o.order_id
        JOIN order_items oi ON r.order_id = oi.order_id
        JOIN product_base pb ON oi.product_id = pb.product_id
        WHERE o.order_status = 'delivered'
    ),
    review_agg AS (
        SELECT category,
               AVG(review_score) as rating
        FROM review_base
        GROUP BY category
    )
    SELECT i.category, i.volume, i.items, i.revenue, i.freight, r.rating
    FROM item_agg i
    LEFT JOIN review_agg r ON i.category = r.category
    WHERE 1=1
    """
    
    params = []
    if categories:
        placeholders = ",".join(["?"] * len(categories))
        query += f" AND i.category IN ({placeholders}) "
        params.extend(categories)
        
    query += f" ORDER BY {sort_by} {sort_order} LIMIT ?"
    params.append(limit)
    
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        data = []
        for row in rows:
            data.append({
                "category": row["category"],
                "volume": row["volume"],
                "items": row["items"],
                "revenue": round(row["revenue"], 2) if row["revenue"] else 0.0,
                "freight": round(row["freight"], 2) if row["freight"] else 0.0,
                "rating": round(row["rating"], 2) if row["rating"] else None
            })
            
        result = {
            "success": True,
            "data": data,
            "metadata": {
                "row_count": len(data),
                "filters_applied": {k: v for k, v in arguments.items() if v is not None},
                "metric_definitions": {
                    "revenue": "SUM(order_items.price)",
                    "volume": "COUNT(DISTINCT order_id)",
                    "items": "COUNT(product_id)",
                    "freight": "SUM(order_items.freight_value)",
                    "rating": "AVG(review_score)"
                }
            }
        }
        return json.dumps(result)
    except Exception as e:
        logger.error(f"DB Error: {e}")
        return json.dumps({
            "success": False,
            "data": None,
            "error": {"code": "DB_ERROR", "message": str(e)},
            "metadata": {}
        })
    finally:
        conn.close()
