import json
import pytest
from fastapi.testclient import TestClient
from backend.main import app
from backend.dashboard.store import DashboardStore
from backend.analytics.chart_builder import ChartBuilder

client = TestClient(app)

def test_bug_fb_001_dashboard_save_contract_compatibility():
    """BUG-FB-001: Backend SaveChartRequest requires title, query, chart_spec, raw_data, insight.
    Frontend payload must conform and succeed with HTTP 200 and status SUCCESS."""
    payload = {
        "title": "Top Categories by Volume",
        "query": "What are the top categories by volume?",
        "chart_spec": {
            "type": "bar",
            "options": {"responsive": True},
            "data": {"labels": ["bed_bath_table", "health_beauty"], "datasets": [{"data": [11115, 9670]}]}
        },
        "raw_data": [
            {"product_category_name": "bed_bath_table", "volume": 11115},
            {"product_category_name": "health_beauty", "volume": 9670}
        ],
        "insight": "Bed Bath Table leads category volume with 11,115 units."
    }
    response = client.post("/api/dashboard/charts", json=payload)
    assert response.status_code == 200
    res_data = response.json()
    assert res_data["status"] == "SUCCESS"

def test_bug_fb_002_dashboard_get_delete_refresh_lifecycle():
    """BUG-FB-002: Dashboard lifecycle (GET, DELETE, REFRESH) must persist and update charts."""
    # 1. Save chart
    payload = {
        "title": "Monthly Revenue 2017",
        "query": "Show monthly revenue for 2017",
        "chart_spec": {"type": "line", "data": {"labels": ["2017-01"], "datasets": [{"data": [1000]}]}},
        "raw_data": [{"month": "2017-01", "revenue": 1000.0}],
        "insight": "Baseline 2017 revenue."
    }
    save_resp = client.post("/api/dashboard/charts", json=payload)
    assert save_resp.status_code == 200
    
    # 2. Get charts and verify presence
    get_resp = client.get("/api/dashboard/charts")
    assert get_resp.status_code == 200
    charts = get_resp.json()["data"]
    assert len(charts) > 0
    saved_chart = next((c for c in charts if c["title"] == "Monthly Revenue 2017"), None)
    assert saved_chart is not None
    chart_id = saved_chart["id"]
    
    # 3. Refresh and diff calculation
    from backend.dashboard.diff_engine import DiffEngine
    new_data = [{"month": "2017-01", "revenue": 1250.0}]
    diff_res = DiffEngine.compare(payload["raw_data"], new_data, "month", "revenue")
    assert diff_res["changes"][0]["relative_diff"] == 0.25
    
    # Update chart in store
    store = DashboardStore()
    store.update_chart(chart_id, payload["chart_spec"], new_data, "Updated revenue.")
    updated_chart = store.get_chart(chart_id)
    assert updated_chart["raw_data"][0]["revenue"] == 1250.0
    
    # 4. Delete chart via REST endpoint
    del_resp = client.delete(f"/api/dashboard/charts/{chart_id}")
    assert del_resp.status_code == 200
    
    # Verify chart is gone
    get_after_resp = client.get("/api/dashboard/charts")
    charts_after = get_after_resp.json()["data"]
    assert not any(c["id"] == chart_id for c in charts_after)

def test_bug_fb_004_dual_axis_chart_scales_preservation():
    """BUG-FB-004: Dual-axis chart builder produces two distinct Y-axes (y and y1).
    Frontend configuration must preserve the secondary axis y1."""
    data = [
        {"seller_id": "seller_1", "state": "SP", "revenue": 50000.0, "orders": 120},
        {"seller_id": "seller_2", "state": "RJ", "revenue": 30000.0, "orders": 85}
    ]
    chart_spec = {"type": "dual_axis_line", "x": "seller_id", "y1": "revenue", "y2": "orders"}
    chart_config = ChartBuilder.build(chart_spec, data)
    
    assert chart_config["type"] == "bar"
    scales = chart_config["options"]["scales"]
    assert "y" in scales, "Primary scale 'y' missing"
    assert "y1" in scales, "Secondary scale 'y1' missing from dual-axis configuration"
    assert scales["y1"]["position"] == "right"
    
    # Datasets must route to respective axes
    datasets = chart_config["data"]["datasets"]
    assert len(datasets) == 2
    assert datasets[0]["yAxisID"] == "y"
    assert datasets[1]["yAxisID"] == "y1"

def test_catalog_guard_contract_and_refusal_schema():
    """Frontend must receive well-defined refusal on out-of-catalog inquiries."""
    from backend.core.catalog_guard import CatalogGuard
    blocked, reason = CatalogGuard.check("What was the marketing campaign ROI?")
    assert blocked is True
    assert "Marketing spend, ad campaigns" in reason

def test_security_headers_and_csp():
    """Verify production security headers (CSP, X-Frame-Options, X-Content-Type-Options) are emitted."""
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.headers.get("X-Frame-Options") == "DENY"
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert "Content-Security-Policy" in resp.headers
    assert "default-src 'self'" in resp.headers["Content-Security-Policy"]


