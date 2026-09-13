import json
import logging
from backend.db.connection import get_connection

logger = logging.getLogger(__name__)

def execute(arguments: dict) -> str:
    group_by = arguments.get("group_by", "overall")
    categories = arguments.get("categories", [])
    seller_ids = arguments.get("seller_ids", [])
    state = arguments.get("state")
    from_date = arguments.get("from_date")
    to_date = arguments.get("to_date")

    # Determine grouping expression
    if group_by == "month":
        group_expr = "strftime('%Y-%m', r.review_creation_date)"
    elif group_by == "state":
        group_expr = "c.customer_state"
    elif group_by == "seller":
        group_expr = "oi.seller_id"
    elif group_by == "category":
        group_expr = "COALESCE(t.product_category_name_english, p.product_category_name, 'unknown')"
    else:
        group_expr = "'overall'"

    # Conditionally include joins only when relevant dimensions are needed
    needs_customer = (group_by == "state" or bool(state))
    needs_items = (group_by in ("seller", "category") or bool(categories) or bool(seller_ids))
    needs_products = (group_by == "category" or bool(categories))

    query = f"""
    WITH base_reviews AS (
        SELECT DISTINCT
               r.review_id,
               r.review_score,
               {group_expr} as grouping
        FROM order_reviews r
        JOIN orders o ON r.order_id = o.order_id
    """
    if needs_customer:
        query += " JOIN customers c ON o.customer_id = c.customer_id\n"
    if needs_items:
        query += " LEFT JOIN order_items oi ON o.order_id = oi.order_id\n"
    if needs_products:
        query += """ LEFT JOIN products p ON oi.product_id = p.product_id
                     LEFT JOIN product_category_name_translation t ON p.product_category_name = t.product_category_name\n"""
    query += " WHERE 1=1\n"
    
    params = []
    
    if state:
        query += " AND c.customer_state = ? "
        params.append(state)
    if from_date:
        query += " AND r.review_creation_date >= ? "
        params.append(from_date)
    if to_date:
        query += " AND r.review_creation_date <= ? "
        params.append(to_date)
    if categories:
        placeholders = ",".join(["?"] * len(categories))
        query += f" AND COALESCE(t.product_category_name_english, p.product_category_name, 'unknown') IN ({placeholders}) "
        params.extend(categories)
    if seller_ids:
        placeholders = ",".join(["?"] * len(seller_ids))
        query += f" AND oi.seller_id IN ({placeholders}) "
        params.extend(seller_ids)

    query += f"""
    )
    SELECT grouping,
           COUNT(DISTINCT review_id) as review_count,
           AVG(review_score) as avg_score,
           SUM(CASE WHEN review_score >= 4 THEN 1 ELSE 0 END) * 100.0 / COUNT(review_id) as positive_share,
           SUM(CASE WHEN review_score <= 2 THEN 1 ELSE 0 END) * 100.0 / COUNT(review_id) as negative_share
    FROM base_reviews
    GROUP BY grouping
    ORDER BY review_count DESC
    """
    
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        data = []
        for row in rows:
            data.append({
                "group": row["grouping"],
                "review_count": row["review_count"],
                "avg_score": round(row["avg_score"], 2) if row["avg_score"] else None,
                "positive_share": round(row["positive_share"], 2) if row["positive_share"] else 0.0,
                "negative_share": round(row["negative_share"], 2) if row["negative_share"] else 0.0
            })
            
        result = {
            "success": True,
            "data": data,
            "metadata": {
                "row_count": len(data),
                "filters_applied": {k: v for k, v in arguments.items() if v is not None}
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
