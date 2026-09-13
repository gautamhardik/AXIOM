import pytest
from backend.agents.llm_agent import LLMAgent
from backend.agents.fallback_agent import FallbackAgent

from backend.mcp.client import mcp_client

@pytest.mark.asyncio
async def test_llm_fallback_failover():
    # Test that LLMAgent uses fallback when API is missing
    agent = LLMAgent()
    agent.openrouter_api_key = None
    agent.gemini_client = None 
    
    try:
        resp = await agent.query("Show me revenue for last year", {})
        assert resp.status == "SUCCESS"
        assert resp.chart_type == "bar" # Fallback always bar
    finally:
        await mcp_client.close()

@pytest.mark.asyncio
async def test_fallback_agent_plural_categories_routing():
    agent = FallbackAgent()
    try:
        resp = await agent.query("Top categories by revenue", {})
        assert resp.status == "SUCCESS"
        assert len(resp.data) > 0
        assert "category" in resp.data[0]
        assert resp.data[0]["category"] in ["health_beauty", "electronics"]
        assert resp.data[0]["revenue"] > 0
    finally:
        await mcp_client.close()

