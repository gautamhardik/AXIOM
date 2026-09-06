import pytest
from backend.models.agent_response import AgentResponse
from backend.analytics.result_composer import ResultComposer

def test_result_composer_dynamic_pairwise_join():
    resp1 = AgentResponse(
        status="SUCCESS",
        query="test query 1",
        data=[
            {"category": "electronics", "revenue": 10000.0, "volume": 100},
            {"category": "furniture", "revenue": 5000.0, "volume": 50}
        ],
        query_context={"plan": {"tool_name": "get_product_category_performance"}}
    )

    resp2 = AgentResponse(
        status="SUCCESS",
        query="test query 2",
        data=[
            {"category": "electronics", "average_score": 4.8},
            {"category": "furniture", "average_score": 3.9}
        ],
        query_context={"plan": {"tool_name": "get_customer_review_analysis"}}
    )

    composed = ResultComposer.compose([resp1, resp2])
    assert composed is not None
    assert len(composed.data) == 2
    assert composed.data[0]["category"] == "electronics"
    assert composed.data[0]["revenue"] == 10000.0
    assert composed.data[0]["average_score"] == 4.8
    assert composed.data[1]["average_score"] == 3.9

def test_result_composer_aliased_grain_join():
    resp1 = AgentResponse(
        status="SUCCESS",
        query="test query delivery",
        data=[
            {"group": "SP", "avg_delivery_days": 4.0, "on_time_rate": 95.0},
            {"group": "RJ", "avg_delivery_days": 6.5, "on_time_rate": 88.0}
        ],
        query_context={"plan": {"tool_name": "get_delivery_performance"}}
    )

    resp2 = AgentResponse(
        status="SUCCESS",
        query="test query reviews by state",
        data=[
            {"state": "SP", "average_score": 4.6},
            {"state": "RJ", "average_score": 4.1}
        ],
        query_context={"plan": {"tool_name": "get_customer_review_analysis"}}
    )

    composed = ResultComposer.compose([resp1, resp2])
    assert composed is not None
    assert len(composed.data) == 2
    assert composed.data[0]["group"] == "SP"
    assert composed.data[0]["average_score"] == 4.6
    assert composed.data[1]["average_score"] == 4.1
