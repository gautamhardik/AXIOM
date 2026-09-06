import pytest
from backend.core.catalog_guard import CatalogGuard
from backend.agents.agent_router import agent_router

def test_catalog_guard_patterns():
    untracked = [
        "What was the marketing campaign ROI?",
        "What is our ad spend this month?",
        "Why did customers abandon carts?",
        "What is the checkout drop-off rate?",
        "What is the company profit and EBITDA?",
        "What will revenue be next quarter?",
        "Forecast sales for next year",
        "What is competitor Amazon market share?",
        "What is customer age distribution?",
        "Why did seller seller_1 lose customers?"
    ]
    
    for q in untracked:
        blocked, reason = CatalogGuard.check(q)
        assert blocked is True, f"Failed to block: {q}"
        assert reason is not None and len(reason) > 10

def test_catalog_guard_allowed_queries():
    allowed = [
        "What is total revenue in 2017?",
        "Show orders by month",
        "Top 5 categories by revenue",
        "Seller performance in SP",
        "Average review score",
        "Payment breakdown by value"
    ]
    
    for q in allowed:
        blocked, _ = CatalogGuard.check(q)
        assert blocked is False, f"Falsely blocked: {q}"

@pytest.mark.asyncio
async def test_end_to_end_catalog_guard_rejection():
    res = await agent_router.route_query("What was our marketing campaign ROI?")
    assert res.status == "SUCCESS"
    assert len(res.data) == 0
    assert "Marketing spend, ad campaigns" in res.insight
    assert res.query_context.get("reason") == "untracked_domain"
