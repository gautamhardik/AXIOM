from backend.core.validator import QueryPlanValidator
from backend.models.query_plan import QueryPlan
from backend.mcp.server import execute_with_validation
import json
import pytest

def test_missing_metric_order_trends():
    plan = QueryPlan(tool_name="get_order_trends", arguments={"group_by": "month"})
    with pytest.raises(ValueError):
        QueryPlanValidator.validate(plan)

def test_negative_limit_validation():
    plan = QueryPlan(tool_name="get_product_category_performance", arguments={"limit": -5})
    with pytest.raises(ValueError, match="limit must be between 1 and 100"):
        QueryPlanValidator.validate(plan)

def test_excessive_limit_validation():
    plan = QueryPlan(tool_name="get_product_category_performance", arguments={"limit": 500})
    with pytest.raises(ValueError, match="limit must be between 1 and 100"):
        QueryPlanValidator.validate(plan)

def test_inverted_date_range_validation():
    plan = QueryPlan(tool_name="get_order_trends", arguments={
        "metric": "revenue",
        "group_by": "month",
        "from_date": "2018-12-31",
        "to_date": "2018-01-01"
    })
    with pytest.raises(ValueError, match="from_date must be <= to_date"):
        QueryPlanValidator.validate(plan)

def test_invalid_state_code_validation():
    plan = QueryPlan(tool_name="get_order_trends", arguments={
        "metric": "revenue",
        "group_by": "month",
        "state": "ZZ"
    })
    with pytest.raises(ValueError, match="Invalid state code"):
        QueryPlanValidator.validate(plan)


def test_mcp_server_error_envelope_on_validation_failure():
    resp_json = execute_with_validation(
        "get_product_category_performance",
        {"limit": -10},
        lambda args: "{}"
    )
    resp = json.loads(resp_json)
    assert resp["success"] is False
    assert resp["data"] is None
    assert resp["error"]["code"] == "INVALID_INPUT"
    assert "limit must be between 1 and 100" in resp["error"]["message"]

def test_universal_limit_validation_on_trends_tool():
    """Bug 4 Regression: Ensures get_order_trends cannot bypass limit bounds."""
    plan = QueryPlan(tool_name="get_order_trends", arguments={"metric": "revenue", "group_by": "month", "limit": 999999})
    with pytest.raises(ValueError, match="limit must be between 1 and 100"):
        QueryPlanValidator.validate(plan)

def test_parameter_resolver_word_boundary_out_of_domain():
    """Bug 1 Regression: Ensures 'percentage' or 'average' does not trigger 'age' out-of-domain."""
    from backend.agents.parameter_resolver import ParameterResolver
    assert ParameterResolver.is_out_of_domain("What percentage of payment value was credit card?") is False
    assert ParameterResolver.is_out_of_domain("What is the average order price?") is False
    assert ParameterResolver.is_out_of_domain("What is the customer age distribution?") is True

def test_parameter_resolver_state_extraction_no_false_substring_match():
    """Bug 2 Regression: Ensures 'top' does not falsely match Tocantins 'TO'."""
    from backend.agents.parameter_resolver import ParameterResolver
    assert ParameterResolver.extract_state("top sellers by revenue") is None
    assert ParameterResolver.extract_state("sellers in SP") == "SP"
    assert ParameterResolver.extract_state("sellers in Rio de Janeiro") == "RJ"

def test_result_composer_no_zero_fabrication_on_partial_failure():
    """Bug 3 Regression: Ensures failed secondary tool does not fabricate zero rating."""
    from backend.analytics.result_composer import ResultComposer
    from backend.models.agent_response import AgentResponse
    resp_a = AgentResponse(
        status="SUCCESS",
        query="test",
        data=[{"category": "electronics", "revenue": 100000.0}],
        query_context={"plan": {"tool_name": "get_product_category_performance"}}
    )
    resp_b_err = AgentResponse(
        status="ERROR",
        query="test",
        data=[],
        query_context={"plan": {"tool_name": "get_customer_review_analysis"}, "error": {"code": "TIMEOUT"}}
    )
    composed = ResultComposer.compose([resp_a, resp_b_err])
    assert len(composed.data) == 1
    assert "average_score" not in composed.data[0]
    assert composed.query_context.get("partial_failure") is True

def test_malformed_date_format_validation():
    """Bug 6 Regression: Ensures malformed date strings are rejected before tool execution."""
    plan_bad_format = QueryPlan(tool_name="get_order_trends", arguments={"metric": "revenue", "group_by": "month", "from_date": "not-a-date"})
    with pytest.raises(ValueError, match="Invalid from_date format"):
        QueryPlanValidator.validate(plan_bad_format)

    plan_bad_calendar = QueryPlan(tool_name="get_order_trends", arguments={"metric": "revenue", "group_by": "month", "from_date": "2017-02-31"})
    with pytest.raises(ValueError, match="Invalid calendar date"):
        QueryPlanValidator.validate(plan_bad_calendar)


