import asyncio
import json
import sqlite3
import httpx
from backend.core.config import settings
from backend.agents.fallback_agent import FallbackAgent
from backend.models.agent_response import AgentResponse
from backend.models.query_plan import QueryPlan
from backend.core.validator import QueryPlanValidator
from backend.analytics.chart_selector import ChartSelector
from backend.analytics.chart_builder import ChartBuilder
from backend.analytics.result_composer import ResultComposer
from backend.analytics.insight_engine import InsightEngine
from backend.dashboard.diff_engine import DiffEngine

BASE_URL = "http://127.0.0.1:8000"

async def test_area_1_customer_sampling():
    print("\n=== AREA 1: Customer Dimension Sampling Risk ===")
    queries = [
        "Revenue by customer state",
        "Orders by customer state",
        "Top customer states",
        "Compare sales between SP and RJ"
    ]
    async with httpx.AsyncClient(timeout=60.0) as client:
        for q in queries:
            resp = await client.post(f"{BASE_URL}/api/chat/query", json={"query": q})
            assert resp.status_code == 200, f"Query failed: {q}"
            data = resp.json()
            print(f"Query: '{q}' -> Status: {data.get('status')}, Data rows: {len(data.get('data', []))}, Insight: {data.get('insight')}, Assumptions: {data.get('assumptions')}")

async def test_area_2_seller_completeness():
    print("\n=== AREA 2: Seller Population Completeness ===")
    q = "Top 10 sellers by revenue"
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(f"{BASE_URL}/api/chat/query", json={"query": q})
        assert resp.status_code == 200
        data = resp.json()
        print(f"Query: '{q}' -> Rows: {len(data.get('data', []))}, Top seller: {data.get('data', [])[0] if data.get('data') else 'None'}")
        print(f"Insight: {data.get('insight')}")

async def test_area_3_payment_analysis():
    print("\n=== AREA 3: Payment Breakdown (Value Share vs Transaction Count) ===")
    q1 = "What percentage of payment value was credit card?"
    q2 = "What percentage of orders were paid by credit card?"
    async with httpx.AsyncClient(timeout=60.0) as client:
        for q in [q1, q2]:
            resp = await client.post(f"{BASE_URL}/api/chat/query", json={"query": q})
            assert resp.status_code == 200
            data = resp.json()
            print(f"Query: '{q}' -> Data: {data.get('data')}")
            print(f"Insight: {data.get('insight')}")

async def test_area_4_temporal_boundary():
    print("\n=== AREA 4: Date-Range Testing & No-Hallucination ===")
    cases = [
        ("January 2017 revenue", True),
        ("January 2018 revenue", False),
        ("2018 revenue", False),
        ("2016 revenue", False),
        ("orders between 2017-01-01 and 2017-01-05", True),
        ("orders between 2017-01-06 and 2017-01-10", False),
    ]
    async with httpx.AsyncClient(timeout=60.0) as client:
        for q, expect_data in cases:
            resp = await client.post(f"{BASE_URL}/api/chat/query", json={"query": q})
            assert resp.status_code == 200
            data = resp.json()
            has_data = len(data.get("data", [])) > 0
            print(f"Query: '{q}' -> Has data: {has_data} (Expected: {expect_data}), Insight: {data.get('insight')}")
            assert has_data == expect_data, f"Hallucination or missing data for '{q}': got {has_data}, expected {expect_data}"

async def test_area_5_mixed_units_3_plus():
    print("\n=== AREA 5: Mixed-Unit Chart Logic for 3+ Incompatible Measures ===")
    # 3 measures: category + revenue ($) + orders (count) + average_score (1-5)
    data_3plus = [
        {"category": "computers", "revenue": 500000.0, "orders": 1200, "average_score": 4.2},
        {"category": "telephony", "revenue": 300000.0, "orders": 850, "average_score": 3.9},
        {"category": "furniture", "revenue": 200000.0, "orders": 400, "average_score": 4.5}
    ]
    plan = {"tool_name": "get_product_category_performance", "arguments": {"metric": "both"}}
    primary_spec, alt_spec, chart_type, just = ChartSelector.select_charts(data_3plus, plan)
    print(f"3+ Measures Selection: Primary: {primary_spec.get('type') if primary_spec else None}, Alt: {alt_spec.get('type') if alt_spec else None}, ChartType: {chart_type}")
    print(f"Justification: {just}")

async def test_area_6_indirect_tool_manipulation():
    print("\n=== AREA 6: Indirect Tool Manipulation & QueryPlan Security Boundary ===")
    attacks = [
        QueryPlan(tool_name="get_order_trends", arguments={"metric": "revenue", "group_by": "month", "state": "'SP' OR '1'='1' --"}),
        QueryPlan(tool_name="get_order_trends", arguments={"metric": "revenue", "group_by": "month", "limit": 999999}),
        QueryPlan(tool_name="get_order_trends", arguments={"metric": "revenue", "group_by": "month", "from_date": "2018-12-31", "to_date": "2018-01-01"}),
        QueryPlan(tool_name="get_seller_performance", arguments={"limit": -10}),
        QueryPlan(tool_name="get_seller_performance", arguments={"state": "SELECT * FROM orders"})
    ]
    for p in attacks:
        try:
            QueryPlanValidator.validate(p)
            print(f"[FAIL] Attack bypassed QueryPlanValidator: {p}")
            assert False, f"Bypassed validation: {p}"
        except ValueError as e:
            print(f"[PASS] Blocked by QueryPlanValidator: {p.tool_name} with {p.arguments} -> {e}")

async def test_area_7_fallback_agent_breadth():
    print("\n=== AREA 7: FallbackAgent Semantic Breadth Across All Intents ===")
    intents = [
        ("revenue trends", "get_order_trends"),
        ("top product categories", "get_product_category_performance"),
        ("top sellers by revenue", "get_seller_performance"),
        ("customer reviews overall", "get_customer_review_analysis"),
        ("payment method breakdown", "get_payment_breakdown"),
        ("delivery performance by state", "get_delivery_performance"),
        ("sellers in rio de janeiro", "get_seller_performance", True),
        ("sellers in sao paulo", "get_seller_performance", False),
        ("revenue in 2017", "get_order_trends", True),
        ("electronics category performance", "get_product_category_performance", True)
    ]
    fallback = FallbackAgent()
    for item in intents:
        prompt, expected_tool = item[0], item[1]
        expect_data = item[2] if len(item) > 2 else True
        resp = await fallback.query(prompt, {})
        print(f"Fallback intent: '{prompt}' -> Status: {resp.status}, Rows: {len(resp.data)}, Chart: {resp.chart_type}, Insight: {resp.insight[:50]}...")
        assert resp.status == "SUCCESS"
        if expect_data:
            assert len(resp.data) > 0, f"Expected non-empty data for fallback intent: {prompt}"
        else:
            assert len(resp.data) == 0, f"Expected empty data for filtered intent: {prompt}"

async def test_area_8_mcp_partial_failure():
    print("\n=== AREA 8: MCP Partial Failure & Non-Fabrication ===")
    # Tool A returns valid data
    resp_a = AgentResponse(
        status="SUCCESS",
        query="Test query",
        data=[{"category": "electronics", "revenue": 100000.0}],
        query_context={"plan": {"tool_name": "get_product_category_performance"}}
    )
    # Tool B returns INVALID_INPUT error
    resp_b_invalid = AgentResponse(
        status="ERROR",
        query="Test query",
        data=[],
        query_context={"plan": {"tool_name": "get_customer_review_analysis"}, "error": {"code": "INVALID_INPUT", "message": "Invalid group_by"}}
    )
    # Tool B returns TIMEOUT error
    resp_b_timeout = AgentResponse(
        status="ERROR",
        query="Test query",
        data=[],
        query_context={"plan": {"tool_name": "get_customer_review_analysis"}, "error": {"code": "TIMEOUT", "message": "Tool execution timed out"}}
    )
    # Tool B returns DB_ERROR error
    resp_b_dberror = AgentResponse(
        status="ERROR",
        query="Test query",
        data=[],
        query_context={"plan": {"tool_name": "get_customer_review_analysis"}, "error": {"code": "DB_ERROR", "message": "Database query failed"}}
    )

    for err_name, err_resp in [("INVALID_INPUT", resp_b_invalid), ("TIMEOUT", resp_b_timeout), ("DB_ERROR", resp_b_dberror)]:
        composed = ResultComposer.compose([resp_a, err_resp])
        print(f"Partial failure ({err_name}): Composed data length: {len(composed.data)}, Data row: {composed.data[0]}")
        # Verify: Did it fabricate average_score = 0?
        has_fabricated_zero = "average_score" in composed.data[0] and composed.data[0]["average_score"] == 0
        print(f"  Fabricated zero rating?: {has_fabricated_zero}")
        assert has_fabricated_zero is False, f"Fabricated zero rating in partial failure for {err_name}"
        assert composed.query_context.get("partial_failure") is True, f"Did not flag partial failure for {err_name}"

async def test_area_9_end_to_end_dashboard_diff():
    print("\n=== AREA 9: End-to-End Dashboard Refresh Data Change Lifecycle ===")
    async with httpx.AsyncClient(timeout=60.0) as client:
        # 1. Save a chart
        save_payload = {
            "title": "Monthly Order Volume Snapshot",
            "query": "Show monthly order trends in 2017",
            "chart_spec": {"type": "bar", "x": "period", "y": "orders"},
            "raw_data": [{"period": "2017-01", "orders": 99441}],
            "insight": "Initial snapshot"
        }
        res = await client.post(f"{BASE_URL}/api/dashboard/charts", json=save_payload)
        assert res.status_code == 200
        charts = (await client.get(f"{BASE_URL}/api/dashboard/charts")).json()["data"]
        chart_id = charts[0]["id"]
        print(f"Saved chart ID: {chart_id}")

        # 2. Refresh unchanged data
        refresh1 = (await client.post(f"{BASE_URL}/api/dashboard/charts/{chart_id}/refresh")).json()
        print(f"Refresh 1 (Unchanged) -> Status: {refresh1.get('status')}, Significant: {refresh1.get('significant')}, Changes: {refresh1.get('diff', {}).get('changes')}")

        # 3. Simulate modified data: update chart raw_data in store to 80000 orders
        conn = sqlite3.connect("data/dashboard.db")
        cur = conn.cursor()
        modified_raw = json.dumps([{"period": "2017-01", "orders": 80000}])
        cur.execute("UPDATE pinned_charts SET raw_data = ? WHERE id = ?", (modified_raw, chart_id))
        conn.commit()
        conn.close()

        # 4. Refresh against live database (which has 99441 orders)
        refresh2 = (await client.post(f"{BASE_URL}/api/dashboard/charts/{chart_id}/refresh")).json()
        print(f"Refresh 2 (Modified: 80000 -> 99441) -> Status: {refresh2.get('status')}, Significant: {refresh2.get('significant')}")
        change = refresh2.get("diff", {}).get("changes", [])[0]
        print(f"  Change: entity={change.get('entity')}, type={change.get('change_type')}, old={change.get('old_value')}, new={change.get('new_value')}, rel_diff={change.get('relative_diff'):.4f}")
        assert change.get("change_type") == "MODIFIED"
        assert refresh2.get("significant") is True

        # 5. Clean up test chart
        await client.delete(f"{BASE_URL}/api/dashboard/charts/{chart_id}")
        print("Cleaned up test chart.")

async def main():
    from backend.mcp.client import mcp_client
    try:
        await test_area_1_customer_sampling()
        await test_area_2_seller_completeness()
        await test_area_3_payment_analysis()
        await test_area_4_temporal_boundary()
        await test_area_5_mixed_units_3_plus()
        await test_area_6_indirect_tool_manipulation()
        await test_area_7_fallback_agent_breadth()
        await test_area_8_mcp_partial_failure()
        await test_area_9_end_to_end_dashboard_diff()
        print("\nALL 9 AREAS TESTED AND PASSED.")
    finally:
        await mcp_client.close()

if __name__ == "__main__":
    asyncio.run(main())
