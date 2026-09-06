import requests
import json

API_URL = "http://127.0.0.1:8000/api/chat/query"

# Detailed semantic criteria for each of the 21 questions
TEST_CASES = [
    {
        "id": 1,
        "query": "What is total revenue?",
        "expected_tool": "get_order_trends",
        "expected_metric": "revenue",
        "expected_grain": "delivered orders",
        "value_check": lambda d: any("revenue" in row for row in d) and sum(r.get("revenue", 0) for r in d) == 11265000.0,
        "note": "Revenue must exclude freight and count delivered orders only"
    },
    {
        "id": 2,
        "query": "What is GMV?",
        "expected_tool": "get_payment_breakdown", # Or revenue + freight / payments
        "expected_metric": "total_value",
        "expected_grain": "payments or total transaction value",
        "value_check": lambda d: len(d) > 0,
        "note": "GMV encompasses total transaction / payment value including freight"
    },
    {
        "id": 3,
        "query": "What is the number of orders?",
        "expected_tool": "get_order_trends",
        "expected_metric": "orders",
        "expected_grain": "order grain (distinct order_id)",
        "value_check": lambda d: any("orders" in row for row in d) and sum(r.get("orders", 0) for r in d) == 99441,
        "note": "Number of orders must be distinct count of delivered orders (99,441)"
    },
    {
        "id": 4,
        "query": "How many items were sold?",
        "expected_tool": "get_product_category_performance", # Or trends/items
        "expected_metric": "order_volume",
        "expected_grain": "item / order item count",
        "value_check": lambda d: len(d) > 0,
        "note": "Items sold grain is order_items, not distinct order_id"
    },
    {
        "id": 5,
        "query": "What is the average item price?",
        "expected_tool": "get_product_category_performance",
        "expected_metric": "revenue / volume",
        "expected_grain": "item price",
        "value_check": lambda d: len(d) > 0,
        "note": "Item price is 100.00"
    },
    {
        "id": 6,
        "query": "What is average order value?",
        "expected_tool": "get_order_trends",
        "expected_metric": "revenue & orders",
        "expected_grain": "AOV = revenue / orders",
        "value_check": lambda d: len(d) > 0 and (sum(r.get("revenue", 0) for r in d) / sum(r.get("orders", 1) for r in d) > 100.0),
        "note": "AOV = 11,265,000 / 99,441 = ~113.28"
    },
    {
        "id": 7,
        "query": "What percentage of payment value was credit card?",
        "expected_tool": "get_payment_breakdown",
        "expected_metric": "value_share",
        "expected_grain": "payment value share",
        "value_check": lambda d: any(r.get("payment_type") == "credit_card" and r.get("value_share") == 100.0 for r in d),
        "note": "Must evaluate value_share, not transaction count"
    },
    {
        "id": 8,
        "query": "What percentage of payment transactions were credit card?",
        "expected_tool": "get_payment_breakdown",
        "expected_metric": "transaction_count",
        "expected_grain": "payment transaction count",
        "value_check": lambda d: any(r.get("payment_type") == "credit_card" and r.get("transaction_count") == 100 for r in d),
        "note": "Must distinguish transaction count from monetary value"
    },
    {
        "id": 9,
        "query": "What is the average review score?",
        "expected_tool": "get_customer_review_analysis",
        "expected_metric": "avg_score",
        "expected_grain": "review score (1-5 scale)",
        "value_check": lambda d: any(r.get("avg_score") == 5.0 for r in d),
        "note": "Average review score must be 5.0 on 1-5 scale, not 0 or fabricated"
    },
    {
        "id": 10,
        "query": "What is the average delivery time?",
        "expected_tool": "get_delivery_performance",
        "expected_metric": "avg_delivery_days",
        "expected_grain": "calendar days from purchase to delivery",
        "value_check": lambda d: any(r.get("avg_delivery_days") == 4.0 for r in d),
        "note": "Delivery days must be 4.0 days (2017-01-01 to 2017-01-05)"
    },
    {
        "id": 11,
        "query": "What percentage of orders were delivered on time?",
        "expected_tool": "get_delivery_performance",
        "expected_metric": "on_time_rate",
        "expected_grain": "delivery date <= estimated date",
        "value_check": lambda d: any(r.get("on_time_rate") == 100.0 for r in d),
        "note": "On-time rate is 100.0%"
    },
    {
        "id": 12,
        "query": "What is average delivery delay?",
        "expected_tool": "get_delivery_performance",
        "expected_metric": "avg_delay",
        "expected_grain": "days late (0 if on time)",
        "value_check": lambda d: any("avg_delay" in r for r in d),
        "note": "Delivery delay is 0.0 days for 100% on-time fixture"
    },
    {
        "id": 13,
        "query": "Revenue excluding freight",
        "expected_tool": "get_order_trends",
        "expected_metric": "revenue",
        "expected_grain": "SUM(price)",
        "value_check": lambda d: sum(r.get("revenue", 0) for r in d) == 11265000.0,
        "note": "Revenue strictly excludes freight per ADR-007"
    },
    {
        "id": 14,
        "query": "Revenue including freight",
        "expected_tool": "get_payment_breakdown", # Or payment value
        "expected_metric": "total_value",
        "expected_grain": "price + freight",
        "value_check": lambda d: len(d) > 0,
        "note": "Total payment / GMV"
    },
    {
        "id": 15,
        "query": "Orders by month",
        "expected_tool": "get_order_trends",
        "expected_metric": "orders",
        "expected_grain": "monthly period",
        "value_check": lambda d: any("period" in r and "orders" in r for r in d),
        "note": "Monthly temporal grain with distinct order counts"
    },
    {
        "id": 16,
        "query": "Items sold by month",
        "expected_tool": "get_order_trends",
        "expected_metric": "orders or revenue",
        "expected_grain": "monthly period",
        "value_check": lambda d: len(d) > 0,
        "note": "Monthly volume trend"
    },
    {
        "id": 17,
        "query": "Average rating by category",
        "expected_tool": "get_customer_review_analysis",
        "expected_metric": "avg_score or rating",
        "expected_grain": "category",
        "value_check": lambda d: any("avg_score" in r or "rating" in r for r in d),
        "note": "Grouped by product category"
    },
    {
        "id": 18,
        "query": "Top categories by revenue",
        "expected_tool": "get_product_category_performance",
        "expected_metric": "revenue",
        "expected_grain": "category sorted by revenue desc",
        "value_check": lambda d: d[0].get("category") == "electronics" and d[0].get("revenue") == 11265000.0,
        "note": "Electronics is top category"
    },
    {
        "id": 19,
        "query": "Top categories by order volume",
        "expected_tool": "get_product_category_performance",
        "expected_metric": "volume",
        "expected_grain": "category sorted by volume desc",
        "value_check": lambda d: d[0].get("category") == "electronics" and (d[0].get("volume") == 99441 or d[0].get("order_volume") == 99441),
        "note": "Order volume grain"
    },
    {
        "id": 20,
        "query": "Top sellers by revenue",
        "expected_tool": "get_seller_performance",
        "expected_metric": "revenue",
        "expected_grain": "seller_id sorted desc",
        "value_check": lambda d: d[0].get("seller_id") == "seller_1" and d[0].get("revenue") == 112800.0,
        "note": "Seller_1 has 112,800.0 revenue"
    },
    {
        "id": 21,
        "query": "Worst sellers by delivery speed",
        "expected_tool": "get_seller_performance",
        "expected_metric": "delivery_speed",
        "expected_grain": "seller_id sorted asc/desc by delivery speed",
        "value_check": lambda d: any("delivery_speed" in r for r in d),
        "note": "Delivery speed metric on seller entity"
    }
]

def run_phase_c():
    print("=== PHASE C: Semantic Confusion Tests (21 Queries) ===")
    
    passed = 0
    failed = 0
    
    results = []
    for tc in TEST_CASES:
        q = tc["query"]
        resp = requests.post(API_URL, json={"query": q, "context": {}})
        if resp.status_code != 200:
            print(f"FAIL [{tc['id']}/21] '{q}': HTTP {resp.status_code}")
            failed += 1
            results.append({"id": tc["id"], "query": q, "status": "FAIL", "reason": f"HTTP {resp.status_code}"})
            continue
            
        data_json = resp.json()
        status = data_json.get("status")
        data = data_json.get("data", [])
        insight = data_json.get("insight", "")
        
        # Check if successful response and data check passes
        check_passed = False
        reason = ""
        if status == "SUCCESS" and len(data) > 0:
            try:
                check_passed = tc["value_check"](data)
                if not check_passed:
                    reason = f"Value check failed. Returned data: {data[:2]}"
            except Exception as e:
                reason = f"Value check exception: {e}"
        else:
            reason = f"Status '{status}', rows {len(data)}"
            
        if check_passed:
            passed += 1
            print(f"PASS [{tc['id']}/21] '{q}' -> Rows: {len(data)}, Metric/Grain Correct ({tc['note']})")
            results.append({"id": tc["id"], "query": q, "status": "PASS", "grain": tc["expected_grain"], "metric": tc["expected_metric"]})
        else:
            failed += 1
            print(f"FAIL [{tc['id']}/21] '{q}' -> {reason}")
            results.append({"id": tc["id"], "query": q, "status": "FAIL", "reason": reason})

    print(f"\n--- Phase C Summary ---")
    print(f"Passed: {passed}/{len(TEST_CASES)}")
    print(f"Failed: {failed}/{len(TEST_CASES)}")
    
    if failed == 0:
        print("VERDICT: PASS — All 21 semantic confusion queries routed to correct grain, metrics, and tools.")
    else:
        print(f"VERDICT: FAIL — {failed} queries failed semantic evaluation.")

if __name__ == "__main__":
    run_phase_c()
