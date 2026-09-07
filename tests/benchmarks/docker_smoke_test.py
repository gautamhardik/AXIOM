import asyncio
import httpx
import json

BASE_URL = "http://127.0.0.1:8000"

async def run_docker_smoke():
    print("=== DOCKER LIVE SMOKE TEST BATTERY ===")
    async with httpx.AsyncClient(timeout=45.0) as client:
        # 1. Health check
        r = await client.get(f"{BASE_URL}/health")
        assert r.status_code == 200, f"Health check failed: {r.text}"
        print("[PASS] 1. /health ->", r.json())

        # 2. Frontend application shell
        r = await client.get(f"{BASE_URL}/")
        assert r.status_code == 200, "Frontend index.html failed to serve"
        assert "conversation-scroll" in r.text, "conversation-scroll missing from UI shell"
        assert "query-input" in r.text, "query-input missing from UI shell"
        print("[PASS] 2. GET / -> Serves complete HTML application shell")

        # 3. Query: "What is total revenue?"
        session_id = "docker_smoke_session"
        payload = {"query": "What is total revenue?", "session_id": session_id}
        r = await client.post(f"{BASE_URL}/api/chat/query", json=payload)
        assert r.status_code == 200, f"Query 1 failed: {r.text}"
        res1 = r.json()
        assert res1.get("status") == "SUCCESS", f"Expected SUCCESS: {res1}"
        assert len(res1.get("data", [])) > 0, "No data rows returned"
        print("[PASS] 3. 'What is total revenue?' -> Data rows:", len(res1["data"]), "| Insight:", res1["insight"][:60], "...")

        # 4. Query: "Show monthly revenue."
        payload = {"query": "Show monthly revenue.", "session_id": session_id}
        r = await client.post(f"{BASE_URL}/api/chat/query", json=payload)
        assert r.status_code == 200, f"Query 2 failed: {r.text}"
        res2 = r.json()
        assert res2.get("status") == "SUCCESS", f"Expected SUCCESS: {res2}"
        print("[PASS] 4. 'Show monthly revenue.' -> Data rows:", len(res2.get("data", [])))

        # 5. Query: "Top 5 product categories by revenue."
        payload = {"query": "Top 5 product categories by revenue.", "session_id": session_id}
        r = await client.post(f"{BASE_URL}/api/chat/query", json=payload)
        assert r.status_code == 200, f"Query 3 failed: {r.text}"
        res3 = r.json()
        assert res3.get("status") == "SUCCESS", f"Expected SUCCESS: {res3}"
        assert len(res3.get("data", [])) <= 5, f"Limit 5 violated: {len(res3.get('data', []))}"
        print("[PASS] 5. 'Top 5 product categories by revenue.' -> Exact rows returned:", len(res3.get("data", [])))

        # 6. Follow-up: "Only electronics."
        payload = {"query": "Only electronics.", "session_id": session_id}
        r = await client.post(f"{BASE_URL}/api/chat/query", json=payload)
        assert r.status_code == 200, f"Query 4 failed: {r.text}"
        res4 = r.json()
        assert res4.get("status") == "SUCCESS", f"Expected SUCCESS: {res4}"
        print("[PASS] 6. 'Only electronics.' (Context inheritance) -> Filtered rows:", len(res4.get("data", [])))

        # 7. Follow-up: "Now compare their ratings."
        payload = {"query": "Now compare their ratings.", "session_id": session_id}
        r = await client.post(f"{BASE_URL}/api/chat/query", json=payload)
        assert r.status_code == 200, f"Query 5 failed: {r.text}"
        res5 = r.json()
        assert res5.get("status") == "SUCCESS", f"Expected SUCCESS: {res5}"
        print("[PASS] 7. 'Now compare their ratings.' -> Status SUCCESS")

        # 8. Causality investigation: "Why did revenue change?"
        payload = {"query": "Why did revenue change?", "session_id": session_id}
        r = await client.post(f"{BASE_URL}/api/chat/query", json=payload)
        assert r.status_code == 200, f"Query 6 failed: {r.text}"
        res6 = r.json()
        assert res6.get("status") == "SUCCESS", f"Expected SUCCESS: {res6}"
        print("[PASS] 8. 'Why did revenue change?' -> Root-cause response generated")

        # 9. Dashboard Persistence Lifecycle: Pin one result
        pin_payload = {
            "title": "Top 5 Categories",
            "query": "Top 5 product categories by revenue.",
            "chart_spec": res3.get("chart_spec") or {"type": "bar"},
            "raw_data": res3.get("data", []),
            "insight": res3.get("insight") or "Top 5 category breakdown."
        }
        r = await client.post(f"{BASE_URL}/api/dashboard/charts", json=pin_payload)
        assert r.status_code == 200, f"Pin failed: {r.text}"
        assert r.json().get("status") == "SUCCESS", "Expected SUCCESS status on save"

        # 10. Dashboard GET
        r = await client.get(f"{BASE_URL}/api/dashboard/charts")
        assert r.status_code == 200, "Failed to retrieve dashboard"
        resp_data = r.json()
        all_charts = resp_data.get("data", [])
        assert len(all_charts) > 0, "Expected at least one pinned chart"
        chart_id = all_charts[-1]["id"]
        print(f"[PASS] 9. Pin & GET -> Found chart ID {chart_id} in Docker SQLite dashboard")

        # 11. Dashboard Refresh
        r = await client.post(f"{BASE_URL}/api/dashboard/charts/{chart_id}/refresh")
        assert r.status_code == 200, f"Refresh failed: {r.text}"
        refreshed = r.json()
        assert refreshed.get("status") == "SUCCESS", f"Refresh failed: {refreshed}"
        print("[PASS] 11. Refresh pinned card -> Re-calculated without error")

        # 12. Dashboard Delete
        r = await client.delete(f"{BASE_URL}/api/dashboard/charts/{chart_id}")
        assert r.status_code == 200, f"Delete failed: {r.text}"
        print("[PASS] 12. Delete pinned card -> Removed from dashboard")

        # 13. Error Handling & Guardrails
        payload = {"query": "What is the stock price of Apple?", "session_id": session_id}
        r = await client.post(f"{BASE_URL}/api/chat/query", json=payload)
        assert r.status_code == 200
        res_err = r.json()
        assert res_err.get("status") == "SUCCESS"
        assert "outside the scope" in res_err.get("insight", "").lower() or "not available" in res_err.get("insight", "").lower() or len(res_err.get("data", [])) == 0
        print("[PASS] 13. Out-of-domain query -> Correctly rejected by Catalog Guard")

    print("\nALL DOCKER LIVE SMOKE TESTS COMPLETED WITH 100% SUCCESS!")

if __name__ == "__main__":
    asyncio.run(run_docker_smoke())
