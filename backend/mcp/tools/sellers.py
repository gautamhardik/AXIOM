import json
import logging
from backend.db.connection import get_connection

logger = logging.getLogger(__name__)

def execute(arguments: dict) -> str:
    """
    Executes get_seller_performance tool.
    Input arguments: limit (10 to 100), state (optional), sort_by, sort_order
    """
    limit = min(max(arguments.get("limit", 10), 10), 100)
    state = arguments.get("state")
    sort_by = arguments.get("sort_by", "revenue")
    sort_order = arguments.get("sort_order", "desc").upper()
    
    if sort_order not in ("ASC", "DESC"):
        sort_order = "DESC"
    valid_sorts = {"revenue": "revenue", "orders": "fulfilled_orders", "rating": "rating", "delivery_speed": "delivery_speed"}
    order_col = valid_sorts.get(sort_by, "revenue")

    query = """
    WITH delivered_items AS (
        SELECT oi.order_id, oi.seller_id, oi.price,
               o.order_purchase_timestamp, o.order_delivered_customer_date
        FROM order_items oi
        JOIN orders o ON oi.order_id = o.order_id
        WHERE o.order_status = 'delivered'
    ),
    seller_base AS (
        SELECT seller_id, seller_state as state, seller_city as city
        FROM sellers
    ),
    seller_agg AS (
        SELECT sb.seller_id, sb.state, sb.city,
               COUNT(DISTINCT di.order_id) as fulfilled_orders,
               SUM(di.price) as revenue,
               AVG(julianday(di.order_delivered_customer_date) - julianday(di.order_purchase_timestamp)) as delivery_speed
        FROM seller_base sb
        JOIN delivered_items di ON sb.seller_id = di.seller_id
        GROUP BY sb.seller_id, sb.state, sb.city
    ),
    deduped_reviews AS (
        SELECT order_id, AVG(review_score) as order_review_score
        FROM order_reviews
        GROUP BY order_id
    ),
    review_base AS (
        SELECT DISTINCT r.order_id, oi.seller_id, r.order_review_score as review_score
        FROM deduped_reviews r
        JOIN orders o ON r.order_id = o.order_id
        JOIN order_items oi ON r.order_id = oi.order_id
        WHERE o.order_status = 'delivered'
    ),
    review_agg AS (
        SELECT seller_id,
               AVG(review_score) as rating
        FROM review_base
        GROUP BY seller_id
    )
    SELECT sa.seller_id, sa.state, sa.city, sa.fulfilled_orders, sa.revenue, sa.delivery_speed, ra.rating
    FROM seller_agg sa
    LEFT JOIN review_agg ra ON sa.seller_id = ra.seller_id
    WHERE 1=1
    """
    
    params = []
    if state:
        query += " AND sa.state = ? "
        params.append(state)
        
    query += f" ORDER BY {order_col} {sort_order} LIMIT ?"
    params.append(limit)
    
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        data = []
        for row in rows:
            data.append({
                "seller_id": row["seller_id"],
                "state": row["state"],
                "city": row["city"],
                "fulfilled_orders": row["fulfilled_orders"],
                "revenue": round(row["revenue"], 2) if row["revenue"] else 0.0,
                "delivery_speed": round(row["delivery_speed"], 2) if row["delivery_speed"] else None,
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
                    "fulfilled_orders": "COUNT(DISTINCT order_id) for delivered orders",
                    "delivery_speed": "Days between purchase and delivery",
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
