import json
import logging
from backend.db.connection import get_connection

logger = logging.getLogger(__name__)

def execute(arguments: dict) -> str:
    """
    Executes get_order_trends tool.
    Input arguments: metric, group_by, from_date, to_date, state.
    """
    metric = arguments.get("metric", "both")
    group_by = arguments.get("group_by", "month")
    from_date = arguments.get("from_date")
    to_date = arguments.get("to_date")
    state = arguments.get("state")
    
    if group_by == "month":
        period_expr = "strftime('%Y-%m', o.order_purchase_timestamp)"
    elif group_by == "year":
        period_expr = "strftime('%Y', o.order_purchase_timestamp)"
    elif group_by == "quarter":
        period_expr = "strftime('%Y', o.order_purchase_timestamp) || '-Q' || ((CAST(strftime('%m', o.order_purchase_timestamp) AS INTEGER) + 2) / 3)"
    else:
        period_expr = "strftime('%Y-%m', o.order_purchase_timestamp)"

    query = f"""
    WITH order_base AS (
        SELECT o.order_id, 
               {period_expr} as period,
               c.customer_state as state,
               o.order_purchase_timestamp
        FROM orders o
        LEFT JOIN customers c ON o.customer_id = c.customer_id
        WHERE o.order_status = 'delivered'
    ),
    revenue_agg AS (
        SELECT oi.order_id, SUM(oi.price) as revenue
        FROM order_items oi
        GROUP BY oi.order_id
    )
    SELECT ob.period, 
           COUNT(DISTINCT ob.order_id) as orders,
           SUM(COALESCE(ra.revenue, 0)) as revenue
    FROM order_base ob
    LEFT JOIN revenue_agg ra ON ob.order_id = ra.order_id
    WHERE 1=1
    """
    
    params = []
    if from_date:
        query += " AND ob.order_purchase_timestamp >= ? "
        params.append(from_date)
    if to_date:
        query += " AND ob.order_purchase_timestamp <= ? "
        params.append(to_date)
    if state:
        query += " AND ob.state = ? "
        params.append(state)
        
    query += " GROUP BY ob.period ORDER BY ob.period ASC"
    
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        data = []
        for row in rows:
            entry = {"period": row["period"]}
            if metric in ("orders", "both"):
                entry["orders"] = row["orders"]
            if metric in ("revenue", "both"):
                entry["revenue"] = round(row["revenue"], 2)
            data.append(entry)
            
        result = {
            "success": True,
            "data": data,
            "metadata": {
                "row_count": len(data),
                "filters_applied": {k: v for k, v in arguments.items() if v is not None},
                "metric_definitions": {
                    "revenue": "SUM(order_items.price) for delivered orders",
                    "orders": "COUNT(DISTINCT order_id) for delivered orders"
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
