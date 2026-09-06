import json
from backend.mcp.tools import orders

def test_order_trends_sql(db_conn):
    cursor = db_conn.cursor()
    cursor.execute("SELECT SUM(price) FROM order_items oi JOIN orders o ON oi.order_id = o.order_id WHERE o.order_status = 'delivered'")
    total_rev = cursor.fetchone()[0] or 0
    assert total_rev >= 0

def test_order_trends_matches_sql_revenue(db_conn):
    cursor = db_conn.cursor()
    cursor.execute("""
        SELECT strftime('%Y-%m', o.order_purchase_timestamp) AS period,
               ROUND(SUM(oi.price), 2) AS expected_rev
        FROM orders o
        JOIN order_items oi ON o.order_id = oi.order_id
        WHERE o.order_status = 'delivered'
        GROUP BY 1
        ORDER BY 1
        LIMIT 1
    """)
    row = cursor.fetchone()
    expected_period, expected_rev = row[0], row[1]
    
    tool_resp = json.loads(orders.execute({"metric": "revenue", "group_by": "month"}))
    assert tool_resp["success"] is True
    tool_row = next(r for r in tool_resp["data"] if r["period"] == expected_period)
    assert abs(tool_row["revenue"] - expected_rev) < 0.01

def test_order_items_foreign_key_integrity(db_conn):
    cursor = db_conn.cursor()
    
    # 1. order_items -> orders must be 100%
    cursor.execute("SELECT COUNT(*) FROM order_items oi LEFT JOIN orders o ON oi.order_id = o.order_id WHERE o.order_id IS NULL")
    assert cursor.fetchone()[0] == 0, "Found orphan order_id references in order_items"

    # 2. order_items -> products must be 100%
    cursor.execute("SELECT COUNT(*) FROM order_items oi LEFT JOIN products p ON oi.product_id = p.product_id WHERE p.product_id IS NULL")
    assert cursor.fetchone()[0] == 0, "Found orphan product_id references in order_items"

    # 3. order_items -> sellers must be 100%
    cursor.execute("SELECT COUNT(*) FROM order_items oi LEFT JOIN sellers s ON oi.seller_id = s.seller_id WHERE s.seller_id IS NULL")
    assert cursor.fetchone()[0] == 0, "Found orphan seller_id references in order_items"

def test_order_items_composite_primary_key_uniqueness(db_conn):
    cursor = db_conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM order_items")
    total_items = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(DISTINCT order_id || '_' || CAST(order_item_id AS TEXT)) FROM order_items")
    distinct_keys = cursor.fetchone()[0]
    
    assert total_items == distinct_keys, f"Composite key (order_id, order_item_id) not unique: {distinct_keys} vs {total_items}"


