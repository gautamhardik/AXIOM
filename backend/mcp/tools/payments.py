import json
import logging
from backend.db.connection import get_connection

logger = logging.getLogger(__name__)

def execute(arguments: dict) -> str:
    """
    Executes get_payment_breakdown tool.
    """
    from_date = arguments.get("from_date")
    to_date = arguments.get("to_date")
    payment_types = arguments.get("payment_types", [])

    query = """
    WITH payments_base AS (
        SELECT p.payment_type, p.payment_value, p.order_id, o.order_purchase_timestamp
        FROM order_payments p
        JOIN orders o ON p.order_id = o.order_id
        WHERE o.order_status = 'delivered'
    """
    
    params = []
    
    if from_date:
        query += " AND o.order_purchase_timestamp >= ? "
        params.append(from_date)
    if to_date:
        query += " AND o.order_purchase_timestamp <= ? "
        params.append(to_date)
        
    query += "), total_sum AS (SELECT SUM(payment_value) as grand_total FROM payments_base) "
    
    query += """
    SELECT pb.payment_type, 
           SUM(pb.payment_value) as total_value,
           COUNT(*) as transaction_count,
           SUM(pb.payment_value) * 100.0 / (SELECT grand_total FROM total_sum) as value_share
    FROM payments_base pb
    WHERE 1=1
    """
    
    if payment_types:
        placeholders = ",".join(["?"] * len(payment_types))
        query += f" AND pb.payment_type IN ({placeholders}) "
        params.extend(payment_types)
        
    query += " GROUP BY pb.payment_type ORDER BY total_value DESC "
    
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        data = []
        for row in rows:
            data.append({
                "payment_type": row["payment_type"],
                "total_value": round(row["total_value"], 2) if row["total_value"] else 0.0,
                "transaction_count": row["transaction_count"],
                "value_share": round(row["value_share"], 2) if row["value_share"] else 0.0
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
