import pytest
from backend.analytics.stat_extractor import StatExtractor
from backend.analytics.insight_engine import InsightEngine

def test_stat_extractor_trends():
    mock_data = [
        {"period": "2017-01", "revenue": 1000.0, "orders": 10},
        {"period": "2017-02", "revenue": 1500.0, "orders": 15},
        {"period": "2017-03", "revenue": 2000.0, "orders": 20}
    ]
    plan = {"tool_name": "get_order_trends", "arguments": {"metric": "revenue", "group_by": "month"}}
    
    profile = StatExtractor.extract_profile(mock_data, plan)
    assert profile["total"] == 4500.0
    assert profile["peak_period"] == "2017-03"
    assert profile["peak_value"] == 2000.0
    assert profile["trough_period"] == "2017-01"
    assert profile["period_growth_pct"] == 100.0

    insight = InsightEngine.generate_insight(mock_data, plan)
    assert "Revenue peaked in 2017-03 at R$ 2,000.00" in insight
    assert "cumulative R$ 4,500.00" in insight
    assert "Prepare inventory" in insight

def test_stat_extractor_categories():
    mock_data = [
        {"category": "electronics", "revenue": 50000.0, "volume": 500, "rating": 4.5},
        {"category": "furniture", "revenue": 30000.0, "volume": 300, "rating": 4.2},
        {"category": "toys", "revenue": 20000.0, "volume": 200, "rating": 4.1}
    ]
    plan = {"tool_name": "get_product_category_performance", "arguments": {"sort_by": "revenue"}}
    
    profile = StatExtractor.extract_profile(mock_data, plan)
    assert profile["top_entity"] == "electronics"
    assert profile["top_value"] == 50000.0
    assert profile["top3_share_pct"] == 100.0

    insight = InsightEngine.generate_insight(mock_data, plan)
    assert "The top performing category is electronics with R$ 50,000.00" in insight
    assert "top 3 categories account for 100.0%" in insight
    assert "4.50/5 stars" in insight
