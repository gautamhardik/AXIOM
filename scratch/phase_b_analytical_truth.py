import sqlite3
import requests
import json
import asyncio
from backend.core.config import settings
from backend.mcp.client import MCPClientManager

API_URL = "http://127.0.0.1:8000/api/chat/query"

async def test_mcp_tools():
    client = MCPClientManager()
    await client.initialize()
    
    async def invoke(tool_name, args):
        res = await client.call_tool(tool_name, args)
        return json.loads(res.content[0].text)
        
    try:
        # 1. Order trends (monthly 2017)
        trends = await invoke("get_order_trends", {"metric": "both", "group_by": "month", "from_date": "2017-01-01", "to_date": "2017-12-31"})
        # 2. Categories
        cats = await invoke("get_product_category_performance", {"limit": 10})
        # 3. Sellers
        sellers = await invoke("get_seller_performance", {"limit": 10})
        # 4. Reviews
        reviews = await invoke("get_customer_review_analysis", {})
        # 5. Payments
        payments = await invoke("get_payment_breakdown", {})
        # 6. Delivery
        delivery = await invoke("get_delivery_performance", {})
    finally:
        await client.close()
        
    return {
        "trends": trends,
        "cats": cats,
        "sellers": sellers,
        "reviews": reviews,
        "payments": payments,
        "delivery": delivery
    }

def run_phase_b():
    print("=== PHASE B: Analytical Truth Verification ===")
    conn = sqlite3.connect(settings.DB_PATH)
    cur = conn.cursor()
    
    # 1. Delivered revenue: SUM(oi.price) WHERE o.order_status = 'delivered'
    cur.execute("""
        SELECT SUM(oi.price) 
        FROM order_items oi
        JOIN orders o ON oi.order_id = o.order_id
        WHERE o.order_status = 'delivered'
    """)
    ref_revenue = cur.fetchone()[0]
    
    # 2. Delivered GMV: SUM(oi.price + oi.freight_value) WHERE o.order_status = 'delivered'
    cur.execute("""
        SELECT SUM(oi.price + oi.freight_value)
        FROM order_items oi
        JOIN orders o ON oi.order_id = o.order_id
        WHERE o.order_status = 'delivered'
    """)
    ref_gmv = cur.fetchone()[0]
    
    # 3. Delivered order count: COUNT(DISTINCT o.order_id) WHERE o.order_status = 'delivered'
    cur.execute("""
        SELECT COUNT(DISTINCT o.order_id)
        FROM orders o
        WHERE o.order_status = 'delivered'
    """)
    ref_orders = cur.fetchone()[0]
    
    # 4. Delivered item count: COUNT(oi.order_item_id) WHERE o.order_status = 'delivered'
    cur.execute("""
        SELECT COUNT(*)
        FROM order_items oi
        JOIN orders o ON oi.order_id = o.order_id
        WHERE o.order_status = 'delivered'
    """)
    ref_items = cur.fetchone()[0]
    
    # 5. Average review score: AVG(review_score)
    cur.execute("""
        SELECT AVG(review_score)
        FROM order_reviews
    """)
    ref_avg_review = cur.fetchone()[0]
    
    # 6. Average delivery time: AVG(julianday(order_delivered_customer_date) - julianday(order_purchase_timestamp))
    cur.execute("""
        SELECT AVG(julianday(order_delivered_customer_date) - julianday(order_purchase_timestamp))
        FROM orders
        WHERE order_status = 'delivered' 
          AND order_delivered_customer_date IS NOT NULL
          AND order_purchase_timestamp IS NOT NULL
    """)
    ref_avg_delivery_time = cur.fetchone()[0]
    
    # 7. On-time delivery rate: (COUNT(on_time) * 100.0 / COUNT(*))
    cur.execute("""
        SELECT 100.0 * SUM(CASE WHEN julianday(order_delivered_customer_date) <= julianday(order_estimated_delivery_date) THEN 1 ELSE 0 END) / COUNT(*)
        FROM orders
        WHERE order_status = 'delivered'
          AND order_delivered_customer_date IS NOT NULL
    """)
    ref_ontime_rate = cur.fetchone()[0]
    
    # 8. Payment-value share for credit_card
    cur.execute("""
        SELECT 100.0 * SUM(CASE WHEN payment_type = 'credit_card' THEN payment_value ELSE 0 END) / SUM(payment_value)
        FROM order_payments
    """)
    ref_cc_val_share = cur.fetchone()[0]
    
    # 9. Payment transaction count for credit_card
    cur.execute("""
        SELECT COUNT(*)
        FROM order_payments
        WHERE payment_type = 'credit_card'
    """)
    ref_cc_tx_count = cur.fetchone()[0]
    
    # 10. Category revenue (electronics)
    cur.execute("""
        SELECT SUM(oi.price)
        FROM order_items oi
        JOIN orders o ON oi.order_id = o.order_id
        JOIN products p ON oi.product_id = p.product_id
        WHERE o.order_status = 'delivered' AND p.product_category_name = 'electronics'
    """)
    ref_cat_revenue = cur.fetchone()[0]
    
    # 11. Top Seller revenue (seller_1)
    cur.execute("""
        SELECT SUM(oi.price)
        FROM order_items oi
        JOIN orders o ON oi.order_id = o.order_id
        WHERE o.order_status = 'delivered' AND oi.seller_id = 'seller_1'
    """)
    ref_top_seller_revenue = cur.fetchone()[0]
    
    # 12. State-level delivery performance (SP on-time rate and avg delivery)
    cur.execute("""
        SELECT AVG(julianday(o.order_delivered_customer_date) - julianday(o.order_purchase_timestamp))
        FROM orders o
        JOIN customers c ON o.customer_id = c.customer_id
        WHERE o.order_status = 'delivered' AND c.customer_state = 'SP'
    """)
    ref_sp_delivery = cur.fetchone()[0]
    
    conn.close()
    
    print("\n--- Independent Reference SQL Results ---")
    print(f"1. Delivered Revenue:       R$ {ref_revenue:,.2f}")
    print(f"2. Delivered GMV:           R$ {ref_gmv:,.2f}")
    print(f"3. Delivered Orders:        {ref_orders:,}")
    print(f"4. Delivered Items:         {ref_items:,}")
    print(f"5. Avg Review Score:        {ref_avg_review:.2f}")
    print(f"6. Avg Delivery Time (days):{ref_avg_delivery_time:.2f}")
    print(f"7. On-Time Delivery Rate:   {ref_ontime_rate:.2f}%")
    print(f"8. CC Payment Value Share:  {ref_cc_val_share:.2f}%")
    print(f"9. CC Transaction Count:    {ref_cc_tx_count}")
    print(f"10. Electronics Revenue:    R$ {ref_cat_revenue:,.2f}")
    print(f"11. Seller_1 Revenue:       R$ {ref_top_seller_revenue:,.2f}")
    print(f"12. SP Avg Delivery (days): {ref_sp_delivery:.2f}")
    
    # Fetch MCP tool results
    print("\n--- MCP Tool Verification ---")
    mcp_data = asyncio.run(test_mcp_tools())
    
    # Verify MCP Revenue against Reference Revenue
    mcp_rev = sum(r["revenue"] for r in mcp_data["trends"]["data"])
    mcp_orders = sum(r.get("orders", r.get("order_count", 0)) for r in mcp_data["trends"]["data"])
    print(f"MCP Order Trends Revenue:   R$ {mcp_rev:,.2f} (Ratio: {mcp_rev / ref_revenue:.4f})")
    print(f"MCP Order Trends Orders:    {mcp_orders:,} (Ratio: {mcp_orders / ref_orders:.4f})")
    assert abs(mcp_rev - ref_revenue) < 1e-4, f"MCP Revenue mismatch: {mcp_rev} vs {ref_revenue}"
    assert mcp_orders == ref_orders, f"MCP Orders mismatch: {mcp_orders} vs {ref_orders}"
    
    # Verify Category
    top_cat = mcp_data["cats"]["data"][0]
    print(f"MCP Top Category:           {top_cat['category']} -> R$ {top_cat['revenue']:,.2f} (Ref: R$ {ref_cat_revenue:,.2f})")
    assert abs(top_cat["revenue"] - ref_cat_revenue) < 1e-4
    
    # Verify Seller
    top_seller = mcp_data["sellers"]["data"][0]
    print(f"MCP Top Seller:             {top_seller['seller_id']} -> R$ {top_seller['revenue']:,.2f} (Ref: R$ {ref_top_seller_revenue:,.2f})")
    assert abs(top_seller["revenue"] - ref_top_seller_revenue) < 1e-4
    
    # Verify Reviews
    mcp_reviews = mcp_data["reviews"]["data"][0]
    print(f"MCP Avg Review Score:       {mcp_reviews['avg_score']} (Ref: {ref_avg_review:.2f})")
    assert abs(mcp_reviews["avg_score"] - ref_avg_review) < 1e-2
    
    # Verify Payments
    mcp_cc = next(p for p in mcp_data["payments"]["data"] if p["payment_type"] == "credit_card")
    print(f"MCP CC Value Share:         {mcp_cc['value_share']:.2f}% (Ref: {ref_cc_val_share:.2f}%)")
    print(f"MCP CC Transactions:        {mcp_cc['transaction_count']} (Ref: {ref_cc_tx_count})")
    assert abs(mcp_cc["value_share"] - ref_cc_val_share) < 1e-2
    assert mcp_cc["transaction_count"] == ref_cc_tx_count
    
    # Verify Delivery
    mcp_deliv = mcp_data["delivery"]["data"][0]
    print(f"MCP Delivery State:         {mcp_deliv['group']} -> On-time: {mcp_deliv['on_time_rate']:.2f}%, Avg Days: {mcp_deliv['avg_delivery_days']:.2f}")
    assert abs(mcp_deliv["on_time_rate"] - ref_ontime_rate) < 1e-2
    assert abs(mcp_deliv["avg_delivery_days"] - ref_avg_delivery_time) < 1e-2

    # Test Live Chatbot API
    print("\n--- Live Chatbot API Verification (/api/chat) ---")
    test_queries = [
        ("monthly revenue 2017", ref_revenue, "revenue"),
        ("top product categories by revenue", ref_cat_revenue, "revenue"),
        ("top sellers by revenue", ref_top_seller_revenue, "revenue"),
        ("share of credit card payments", ref_cc_val_share, "value_share")
    ]
    
    for q, expected, metric_field in test_queries:
        resp = requests.post(API_URL, json={"query": q, "context": {}})
        assert resp.status_code == 200, f"API failed with {resp.status_code}: {resp.text}"
        res_json = resp.json()
        assert res_json["status"] == "SUCCESS", f"Query '{q}' returned status {res_json['status']}"
        data = res_json["data"]
        assert len(data) > 0, f"No data returned for '{q}'"
        actual = data[0].get(metric_field)
        if metric_field == "revenue" and q == "monthly revenue 2017":
            actual = sum(d["revenue"] for d in data)
        print(f"Chat Query: '{q}' -> {metric_field}={actual} (Expected: {expected}) -> MATCH")
        assert abs(actual - expected) < 1e-2, f"Value mismatch for '{q}': got {actual}, expected {expected}"
        
    print("\nVERDICT: PASS — 100% Analytical Truth & Exact SQL Metric Correspondence Verified.")

if __name__ == "__main__":
    run_phase_b()
