import pytest
from backend.analytics.follow_up_generator import FollowUpGenerator

@pytest.mark.asyncio
async def test_follow_up_capability_validation():
    # Out of domain / unsupported questions must be filtered out
    candidates = [
        {"label": "Check customer CAC", "query": "What is our customer acquisition cost and marketing ad spend?"},
        {"label": "Inspect product profit margin", "query": "What is the net profit margin and COGS for electronics?"},
        {"label": "Which sellers drove most revenue?", "query": "Identify top performing sellers by delivered revenue"},
        {"label": "Which categories had highest volume?", "query": "What are the top 5 product categories by revenue in 2017?"}
    ]
    
    validated = FollowUpGenerator._validate_and_diversify(candidates, [], "Show revenue trends")
    queries = [v["query"] for v in validated]
    
    assert not any("acquisition cost" in q.lower() or "profit margin" in q.lower() for q in queries)
    assert len(validated) >= 2

@pytest.mark.asyncio
async def test_follow_up_semantic_deduplication():
    # Semantic duplicates (same entity & metric) should be discarded
    history = [
        "What are the top 5 product categories by revenue in 2017?"
    ]
    candidates = [
        {"label": "Which categories had highest sales?", "query": "Show product categories with highest revenue"}, # Semantic duplicate
        {"label": "Which sellers drove most volume?", "query": "Which sellers have the highest order volume?"}, # Distinct entity
        {"label": "How did delivery transit speed trend?", "query": "Which sellers have the fastest delivery speed?"} # Distinct metric/domain
    ]
    
    validated = FollowUpGenerator._validate_and_diversify(candidates, history, "Show category revenue")
    queries = [v["query"] for v in validated]
    
    # "Show product categories with highest revenue" must be dropped because history already queried category revenue
    assert not any("categories with highest revenue" in q.lower() for q in queries)
    assert any("sellers" in q.lower() for q in queries)

@pytest.mark.asyncio
async def test_follow_up_calm_tone_cleansing():
    # Hype buzzwords like 'rockstar merchants' must be sanitized
    candidates = [
        {"label": "Who are the rockstar merchants?", "query": "Who are the rockstar merchants driving most sales?"},
        {"label": "Dive deeper into delivery delays", "query": "Dive deeper into delivery delays by state"}
    ]
    
    validated = FollowUpGenerator._validate_and_diversify(candidates, [], "Show revenue")
    for v in validated:
        assert "rockstar" not in v["label"].lower()
        assert "rockstar" not in v["query"].lower()
        assert "dive deeper" not in v["label"].lower()
