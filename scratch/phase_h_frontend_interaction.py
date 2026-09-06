import requests
import json
import sqlite3
from backend.core.config import settings

API_CHAT = "http://127.0.0.1:8000/api/chat/query"
API_DASH = "http://127.0.0.1:8000/api/dashboard/charts"

def test_chat_interaction_variations():
    print("\n--- 1. Testing Chat Interaction Variations ---")
    # A. Normal query
    r_norm = requests.post(API_CHAT, json={"query": "monthly revenue 2017", "context": {}})
    assert r_norm.status_code == 200 and r_norm.json()["status"] == "SUCCESS"
    print("PASS: Normal query returned SUCCESS.")

    # B. Empty query
    r_empty = requests.post(API_CHAT, json={"query": "", "context": {}})
    assert r_empty.status_code == 200
    print(f"PASS: Empty query handled gracefully: status={r_empty.json().get('status')}")

    # C. Extremely long query
    long_q = "revenue " * 500
    r_long = requests.post(API_CHAT, json={"query": long_q, "context": {}})
    assert r_long.status_code == 200
    print(f"PASS: 500-word long query handled gracefully: status={r_long.json().get('status')}")

    # D. Malformed / weird characters
    malf_q = "SELECT * FROM orders; <script>alert(1)</script> \x00\r\n"
    r_malf = requests.post(API_CHAT, json={"query": malf_q, "context": {}})
    assert r_malf.status_code == 200
    print(f"PASS: Malformed & injection query handled without crash: status={r_malf.json().get('status')}")

    # E. Out of scope query
    r_oos = requests.post(API_CHAT, json={"query": "What are current stock prices and demographic census data?", "context": {}})
    assert r_oos.status_code == 200
    assert "outside the scope" in r_oos.json().get("insight", "")
    print("PASS: Out-of-scope query cleanly rejected with explanatory insight.")

    # F. Empty result query
    r_no_res = requests.post(API_CHAT, json={"query": "orders in 2018", "context": {}})
    assert r_no_res.status_code == 200
    assert len(r_no_res.json().get("data", [])) == 0
    assert "empty results" in r_no_res.json().get("insight", "").lower()
    print("PASS: Empty-result query cleanly returned empty state with helpful insight.")

    # G. Repeated queries (idempotence)
    for _ in range(3):
        r_rep = requests.post(API_CHAT, json={"query": "top product categories", "context": {}})
        assert r_rep.status_code == 200 and r_rep.json()["status"] == "SUCCESS"
    print("PASS: Repeated identical queries succeeded deterministically.")

def test_dashboard_full_lifecycle():
    print("\n--- 2. Testing Dashboard Persistence, Refresh & DiffEngine Lifecycle ---")
    # Step 1: Save chart
    payload = {
        "title": "Release Test Chart - Monthly Revenue",
        "query": "monthly revenue 2017",
        "chart_spec": {"type": "bar", "data": {"labels": ["2017-01"], "datasets": [{"data": [11265000.0]}]}},
        "raw_data": [{"period": "2017-01", "revenue": 80000.0}],
        "insight": "Initial snapshot for diff testing"
    }
    r_save = requests.post(API_DASH, json=payload)
    assert r_save.status_code == 200 and r_save.json()["status"] == "SUCCESS"
    print("PASS: Chart successfully saved to dashboard.")

    # Step 2: Get charts and locate saved chart ID
    r_list = requests.get(API_DASH)
    assert r_list.status_code == 200
    charts = r_list.json().get("data", [])
    test_chart = next(c for c in charts if c["title"] == payload["title"])
    chart_id = test_chart["id"]
    print(f"PASS: Located saved chart ID={chart_id}.")

    # Step 3: Refresh chart (re-run query) -> Should detect MODIFIED from 80000.0 to 11265000.0
    r_refresh = requests.post(f"{API_DASH}/{chart_id}/refresh")
    assert r_refresh.status_code == 200
    ref_res = r_refresh.json()
    assert ref_res["status"] == "SUCCESS"
    diff = ref_res.get("diff", {})
    changes = diff.get("changes", [])
    print(f"Diff detected on refresh: {changes}")
    assert len(changes) > 0
    assert changes[0]["change_type"] == "MODIFIED"
    assert ref_res["significant"] is True
    print("PASS: DiffEngine correctly identified MODIFIED entity (+significant change badge).")

    # Step 4: Refresh again without change -> should report no changes
    r_refresh2 = requests.post(f"{API_DASH}/{chart_id}/refresh")
    assert r_refresh2.status_code == 200
    ref_res2 = r_refresh2.json()
    changes2 = ref_res2.get("diff", {}).get("changes", [])
    modified2 = [c for c in changes2 if c.get("change_type") != "UNCHANGED"]
    print(f"Modified changes on unchanged refresh: {modified2}")
    assert len(modified2) == 0
    assert ref_res2["significant"] is False
    print("PASS: Unchanged refresh confirmed (0 modified changes, significant=False).")

    # Step 5: Delete chart
    r_del = requests.delete(f"{API_DASH}/{chart_id}")
    assert r_del.status_code == 200 and r_del.json()["status"] == "SUCCESS"
    print("PASS: Test chart deleted from dashboard.")

    # Step 6: Verify 404 on nonexistent chart
    r_404 = requests.post(f"{API_DASH}/999999/refresh")
    assert r_404.status_code == 404
    print("PASS: Nonexistent chart ID correctly returned 404.")

def test_chart_rendering_types_and_units():
    print("\n--- 3. Testing Chart Types & Unit Compatibility ---")
    chart_queries = [
        ("monthly revenue 2017", ["line", "bar"]),
        ("top product categories", ["bar"]),
        ("share of credit card payments", ["doughnut", "bar"]),
        ("top sellers by revenue", ["bar"]),
        ("delivery delay by state", ["bar"]),
        ("monthly orders and review score 2017", ["dual_axis_line", "bar"])
    ]
    
    for q, acceptable_types in chart_queries:
        resp = requests.post(API_CHAT, json={"query": q, "context": {}})
        assert resp.status_code == 200
        res_json = resp.json()
        chart = res_json.get("chart")
        chart_type = chart.get("type") if chart else None
        print(f"Query: '{q}' -> Chart Type: {chart_type}")
        assert chart_type in acceptable_types, f"Unexpected chart type '{chart_type}' for '{q}'"
        
        # If dual_axis_line, verify y and y1 scale decoupling
        if chart_type == "dual_axis_line":
            scales = chart.get("options", {}).get("scales", {})
            assert "y" in scales and "y1" in scales, f"Dual-axis chart missing independent scales: {scales}"
            print("   PASS: Dual-axis chart has decoupled 'y' and 'y1' scales (no visual scale collapse).")

    print("PASS: All chart specifications adhere to deterministic selection rules.")

def run_phase_h():
    print("=== PHASE H: Frontend Interaction, Dashboard & Chart Validation ===")
    test_chat_interaction_variations()
    test_dashboard_full_lifecycle()
    test_chart_rendering_types_and_units()
    print("\nVERDICT: PASS — Chat variations, dashboard persistence/refresh/diff, and chart types verified.")

if __name__ == "__main__":
    run_phase_h()
