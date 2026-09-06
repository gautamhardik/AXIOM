import json
import logging
from backend.db.connection import get_connection

logger = logging.getLogger(__name__)

def execute(arguments: dict) -> str:
    """
    Executes get_delivery_performance tool.
    """
    group_by = arguments.get("group_by", "state")
    state = arguments.get("state")
    sort_by = arguments.get("sort_by", "on_time_rate")
    sort_order = arguments.get("sort_order", "asc").upper()
    
    if sort_order not in ("ASC", "DESC"):
        sort_order = "ASC"
        
    valid_sorts = {"on_time_rate", "avg_delay", "avg_delivery_days"}
    if sort_by not in valid_sorts:
        sort_by = "on_time_rate"

    if group_by == "month":
        group_col = "strftime('%Y-%m', db.order_purchase_timestamp)"
    else:
        group_col = "db.state"

    query = f"""
    WITH delivery_base AS (
        SELECT o.order_id,
               o.order_purchase_timestamp,
               o.order_delivered_customer_date,
               o.order_estimated_delivery_date,
               c.customer_state as state,
               julianday(o.order_delivered_customer_date) - julianday(o.order_purchase_timestamp) as delivery_days,
               julianday(o.order_delivered_customer_date) - julianday(o.order_estimated_delivery_date) as delay_days
        FROM orders o
        LEFT JOIN customers c ON o.customer_id = c.customer_id
        WHERE o.order_status = 'delivered' 
          AND o.order_delivered_customer_date IS NOT NULL
          AND o.order_estimated_delivery_date IS NOT NULL
    )
    SELECT {group_col} as grouping,
           COUNT(db.order_id) as total_deliveries,
           AVG(db.delivery_days) as avg_delivery_days,
           AVG(CASE WHEN db.delay_days > 0 THEN db.delay_days ELSE 0 END) as avg_delay,
           SUM(CASE WHEN db.delay_days <= 0 THEN 1 ELSE 0 END) * 100.0 / COUNT(db.order_id) as on_time_rate
    FROM delivery_base db
    WHERE 1=1
    """
    
    params = []
    if group_by == "state":
        query += " AND db.state IS NOT NULL "
    if state:
        query += " AND db.state = ? "

        params.append(state)
        
    query += f" GROUP BY {group_col} ORDER BY {sort_by} {sort_order}"
    
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        data = []
        for row in rows:
            data.append({
                "group": row["grouping"],
                "total_deliveries": row["total_deliveries"],
                "avg_delivery_days": round(row["avg_delivery_days"], 2) if row["avg_delivery_days"] else 0.0,
                "avg_delay": round(row["avg_delay"], 2) if row["avg_delay"] else 0.0,
                "on_time_rate": round(row["on_time_rate"], 2) if row["on_time_rate"] else 0.0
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
