import os
import sys
import shutil
import tempfile
import sqlite3
import asyncio
import json
import requests
from backend.core.config import settings
from backend.core.health import verify_mcp_health
from backend.mcp.client import MCPClientManager
from backend.agents.fallback_agent import FallbackAgent
from backend.agents.llm_agent import LLMAgent
from backend.db.loader import create_schema, load_csv_to_table

API_URL = "http://127.0.0.1:8000/api/chat/query"

async def test_mcp_tools_and_health():
    print("\n--- 1. Testing MCP Server Startup & list_tools() ---")
    client = MCPClientManager()
    try:
        await client.initialize()
        tools_resp = await client.list_tools()
        tools = tools_resp.tools
        tool_names = [t.name for t in tools]
        print(f"Found {len(tool_names)} tools: {tool_names}")
        
        expected_tools = [
            "get_order_trends",
            "get_product_category_performance",
            "get_seller_performance",
            "get_customer_review_analysis",
            "get_payment_breakdown",
            "get_delivery_performance"
        ]
        missing = [t for t in expected_tools if t not in tool_names]
        assert not missing, f"Missing MCP tools: {missing}"
        print("PASS: All 6 required MCP tools present.")

        print("\n--- 2. Testing Startup Health Check Module ---")
        healthy = await verify_mcp_health(client)
        print(f"verify_mcp_health() result: {healthy}")
        assert healthy is True, "MCP health check failed!"
        print("PASS: Health check reports healthy.")
    finally:
        await client.close()

def test_clean_db_bootstrap():
    print("\n--- 3. Testing Clean Database Bootstrap in Isolated Directory ---")
    with tempfile.TemporaryDirectory() as tmpdir:
        test_db = os.path.join(tmpdir, "test_clean.db")
        conn = sqlite3.connect(test_db)
        # 1. Create schema
        create_schema(conn)
        
        # Verify tables created
        cur = conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [r[0] for r in cur.fetchall()]
        print(f"Created tables in clean DB: {tables}")
        
        expected_tables = ["orders", "order_items", "products", "sellers", "customers", "order_payments", "order_reviews", "geolocation"]
        for t in expected_tables:
            assert t in tables, f"Missing table {t} in clean schema creation!"
            
        conn.close()
        print("PASS: Clean database bootstrap initialized schema without errors.")

def test_frontend_delivery():
    print("\n--- 4. Testing Frontend Static Delivery & Health ---")
    resp = requests.get("http://127.0.0.1:8000/")
    assert resp.status_code == 200, f"Frontend failed with {resp.status_code}"
    assert "text/html" in resp.headers.get("Content-Type", ""), "Frontend did not return HTML"
    assert "E-Commerce Sales Analytics" in resp.text, "Frontend HTML title missing"
    print("PASS: Frontend index.html served successfully (HTTP 200).")

async def test_api_key_permutations():
    print("\n--- 5. Testing API Key Permutations & Fallback ---")
    from backend.mcp.client import mcp_client
    try:
        # 1. Missing API Key
        agent_missing = LLMAgent()
        agent_missing.openrouter_api_key = ""
        agent_missing.gemini_client = None
        res1 = await agent_missing.query("Show me revenue for 2017", {})
        assert res1.status == "SUCCESS", "Fallback on missing key failed"
        print("PASS: Missing API key cleanly falls back to FallbackAgent.")
        
        # 2. Invalid API Key
        agent_invalid = LLMAgent()
        agent_invalid.openrouter_api_key = "invalid-dummy-key-12345"
        agent_invalid.gemini_client = None
        res2 = await agent_invalid.query("Show me revenue for 2017", {})
        assert res2.status == "SUCCESS", "Fallback on invalid key failed"
        print("PASS: Invalid API key cleanly falls back to FallbackAgent.")
    finally:
        await mcp_client.close()

def run_phase_d():
    print("=== PHASE D: Clean Deployment & Startup Lifecycle Validation ===")
    asyncio.run(test_mcp_tools_and_health())
    test_clean_db_bootstrap()
    test_frontend_delivery()
    asyncio.run(test_api_key_permutations())
    print("\nVERDICT: PASS — Startup, tool verification, schema bootstrap, and API key fallback verified.")

if __name__ == "__main__":
    run_phase_d()
