import pytest
from backend.agents.fallback_agent import FallbackAgent
from backend.agents.parameter_resolver import ParameterResolver

from backend.mcp.client import mcp_client

@pytest.mark.asyncio
async def test_acceptance_query_7_chart():
    # PDF Requirement #7 says "Compare delivery delay vs review score for the worst 5 states."
    # The requirement is that fallback agent always produces a bar chart.
    try:
        agent = FallbackAgent()
        resp = await agent.query("Compare delivery delay vs review score for the worst 5 states.", {})
        assert resp.status == "SUCCESS"
        assert resp.chart_type == "bar"
        assert resp.chart is not None
        assert resp.chart["type"] == "bar"
    finally:
        await mcp_client.close()


def test_parameter_resolver_last_year():
    from_d, to_d, asm = ParameterResolver.resolve_dates("Show me orders from last year")
    assert from_d == "2017-01-01 00:00:00"
    assert to_d == "2017-12-31 23:59:59"

def test_parameter_resolver_out_of_domain():
    assert ParameterResolver.is_out_of_domain("What is the stock price of Apple?") is True
    assert ParameterResolver.is_out_of_domain("Show me the orders") is False

def test_parameter_resolver_explicit_dates():
    from_d, to_d, asm = ParameterResolver.resolve_dates("revenue between 1995-01-01 and 1995-12-31")
    assert from_d == "1995-01-01 00:00:00"
    assert to_d == "1995-12-31 23:59:59"
    assert "1995-01-01" in asm

def test_parameter_resolver_state_mapping():
    assert ParameterResolver.resolve_state("Bahia") == "BA"
    assert ParameterResolver.resolve_state("Santa Catarina") == "SC"
    assert ParameterResolver.resolve_state("Rio de Janeiro") == "RJ"
    assert ParameterResolver.resolve_state("invalid_state") is None

