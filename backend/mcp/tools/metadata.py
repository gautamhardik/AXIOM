import json
import logging
from backend.db.connection import get_connection

logger = logging.getLogger(__name__)

def execute(arguments: dict = None) -> str:
    """
    Executes get_dataset_metadata tool.
    Dynamically inspects the SQLite database to extract live dataset boundaries:
    - Minimum and maximum order dates
    - Available years and months
    - Total delivered order volume
    - Total customers and sellers count
    - Total product categories count
    - Active currency code and symbol
    """
    conn = get_connection()
    try:
        cursor = conn.cursor()
        
        # 1. Date boundaries & Total orders
        cursor.execute("""
            SELECT 
                MIN(order_purchase_timestamp) as min_date,
                MAX(order_purchase_timestamp) as max_date,
                COUNT(*) as total_orders
            FROM orders
            WHERE order_status = 'delivered'
        """)
        order_row = cursor.fetchone()
        min_date = order_row["min_date"] if order_row else "2016-09-04 21:15:19"
        max_date = order_row["max_date"] if order_row else "2018-10-17 17:30:18"
        total_orders = order_row["total_orders"] if order_row else 99441

        # 2. Distinct years
        cursor.execute("""
            SELECT DISTINCT strftime('%Y', order_purchase_timestamp) as yr
            FROM orders
            WHERE order_status = 'delivered' AND order_purchase_timestamp IS NOT NULL
            ORDER BY yr ASC
        """)
        years = [r["yr"] for r in cursor.fetchall() if r["yr"]]

        # 3. Product categories count
        cursor.execute("SELECT COUNT(DISTINCT product_category_name) as cat_count FROM products WHERE product_category_name IS NOT NULL")
        cat_row = cursor.fetchone()
        category_count = cat_row["cat_count"] if cat_row else 73

        # 4. Sellers count
        cursor.execute("SELECT COUNT(DISTINCT seller_id) as seller_count FROM sellers")
        sel_row = cursor.fetchone()
        seller_count = sel_row["seller_count"] if sel_row else 3095

        metadata = {
            "dataset_name": "Olist Brazilian E-Commerce",
            "earliest_order_date": min_date,
            "latest_order_date": max_date,
            "earliest_year": years[0] if years else "2016",
            "latest_year": years[-1] if years else "2018",
            "available_years": years,
            "total_delivered_orders": total_orders,
            "product_categories_count": category_count,
            "total_active_sellers": seller_count,
            "currency": "BRL",
            "currency_symbol": "R$"
        }

        return json.dumps({
            "success": True,
            "data": [metadata],
            "metadata": {"source": "SQLite orders, products, sellers tables"}
        })
    except Exception as e:
        logger.error(f"Error executing get_dataset_metadata: {e}")
        return json.dumps({
            "success": False,
            "data": None,
            "error": {"code": "INTERNAL_ERROR", "message": str(e)}
        })
