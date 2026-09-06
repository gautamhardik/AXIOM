import json
import pytest
import asyncio
from backend.core.validator import QueryPlanValidator
from backend.models.query_plan import QueryPlan
from backend.agents.planner import AnalyticalPlanner
from backend.analytics.insight_engine import InsightEngine
from backend.dashboard.store import DashboardStore
from backend.mcp.tools import reviews, products

def test_bug_001_mcp_client_has_concurrency_lock():
    """BUG-001: MCPClientManager must serialize concurrent calls with an asyncio.Lock."""
    from backend.mcp.client import mcp_client
    assert hasattr(mcp_client, "_lock"), "mcp_client must have an asyncio.Lock instance"
    assert isinstance(mcp_client._lock, asyncio.Lock), "mcp_client._lock must be an asyncio.Lock"

def test_bug_002_reviews_grain_isolation_no_multiplication(db_conn):
    """BUG-002: Review tool must not multiply review count or distort avg_score across multi-item orders."""
    cursor = db_conn.cursor()
    cursor.execute("SELECT COUNT(DISTINCT review_id), AVG(review_score) FROM order_reviews")
    expected_count, expected_avg = cursor.fetchone()
    
    resp_raw = reviews.execute({"group_by": "overall"})
    resp = json.loads(resp_raw)
    assert resp["success"] is True
    row = resp["data"][0]
    
    # Check that review count matches distinct review grain exactly
    assert row["review_count"] == expected_count, f"Review count inflated: {row['review_count']} != {expected_count}"
    assert abs(row["avg_score"] - round(expected_avg, 2)) < 0.01, f"Avg score distorted: {row['avg_score']} != {expected_avg}"

def test_bug_003_planner_category_sort_by_volume():
    """BUG-003: Planner must emit sort_by='volume' instead of unsupported 'order_count' for categories."""
    planner = AnalyticalPlanner()
    plan = planner.create_plan("top categories by volume", {})
    step = plan.steps[0]
    assert step.tool_name == "get_product_category_performance"
    assert step.arguments["sort_by"] == "volume"
    
    # Verify products tool accepts this sort_by without fallback
    resp_raw = products.execute({"sort_by": "volume", "limit": 5})
    resp = json.loads(resp_raw)
    assert resp["success"] is True

def test_bug_004_insight_engine_uses_reviews_avg_score():
    """BUG-004: InsightEngine must use avg_score from get_customer_review_analysis output."""
    data = [{"group": "overall", "review_count": 99224, "avg_score": 4.08, "positive_share": 75.0, "negative_share": 16.67}]
    plan = {"tool_name": "get_customer_review_analysis", "arguments": {"group_by": "overall"}}
    insight = InsightEngine.generate_insight(data, plan)
    assert "4.08 out of 5 stars" in insight
    assert "5.00 out of 5 stars" not in insight

def test_bug_005_dashboard_store_wal_and_busy_timeout():
    """BUG-005: DashboardStore must use WAL mode and busy_timeout for concurrency safety."""
    store = DashboardStore()
    conn = store._get_connection()
    journal = conn.execute("PRAGMA journal_mode;").fetchone()[0]
    busy = conn.execute("PRAGMA busy_timeout;").fetchone()[0]
    conn.close()
    assert journal.lower() == "wal"
    assert busy >= 5000

def test_bug_006_validator_normalizes_state_code_to_uppercase():
    """BUG-006: Validator must uppercase valid state codes so subsequent SQL matches correctly."""
    plan = QueryPlan(tool_name="get_seller_performance", arguments={"state": "sp", "limit": 10})
    validated = QueryPlanValidator.validate(plan)
    assert validated.arguments["state"] == "SP"
