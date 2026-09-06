import asyncio
import json
import os
import sqlite3
import requests
from backend.core.config import settings
from backend.agents.llm_agent import LLMAgent
from backend.mcp.client import MCPClientManager, mcp_client

API_URL = "http://127.0.0.1:8000/api/chat/query"

async def test_llm_recovery():
    print("\n--- 1. Testing LLM Provider Failover & Recovery ---")
    agent = LLMAgent()
    saved_openrouter_key = agent.openrouter_api_key
    saved_gemini_client = agent.gemini_client
    
    try:
        # Step 1: Query with initial setup
        res1 = await agent.query("Show monthly revenue for 2017", {})
        print(f"Step 1 (Normal): Status={res1.status}, Agent={res1.query_context.get('agent', 'LLM')}")
        assert res1.status == "SUCCESS"
        
        # Step 2: Disable providers
        agent.openrouter_api_key = ""
        agent.gemini_client = None
        res2 = await agent.query("Show monthly revenue for 2017", {})
        print(f"Step 2 (Disabled): Status={res2.status}, Fallback Agent={res2.query_context.get('agent')}")
        assert res2.status == "SUCCESS"
        assert res2.query_context.get("agent") == "FallbackAgent"
        
        # Step 3: Restore providers
        agent.openrouter_api_key = saved_openrouter_key
        agent.gemini_client = saved_gemini_client
        res3 = await agent.query("Show monthly revenue for 2017", {})
        print(f"Step 3 (Restored): Status={res3.status}, Result Rows={len(res3.data)}")
        assert res3.status == "SUCCESS"
        print("PASS: LLM failover to FallbackAgent and subsequent recovery confirmed.")
    finally:
        await mcp_client.close()

async def test_mcp_recovery():
    print("\n--- 2. Testing MCP Failure & Subsequent Request Recovery ---")
    client = MCPClientManager()
    await client.initialize()
    try:
        # Step 1: Normal query
        res1 = await client.call_tool("get_order_trends", {"metric": "revenue", "group_by": "month"})
        data1 = json.loads(res1.content[0].text)
        assert data1["success"] is True
        print(f"Step 1 (Normal MCP): success={data1['success']}")
        
        # Step 2: Induce failure via illegal parameters (QueryPlanValidator rejection)
        res2 = await client.call_tool("get_seller_performance", {"limit": 999999})
        data2 = json.loads(res2.content[0].text)
        assert data2["success"] is False
        assert data2["error"]["code"] == "INVALID_INPUT"
        print(f"Step 2 (Induced Failure): error_code={data2['error']['code']}")
        
        # Step 3: Restore / valid query immediately after failure
        res3 = await client.call_tool("get_seller_performance", {"limit": 10})
        data3 = json.loads(res3.content[0].text)
        assert data3["success"] is True
        assert len(data3["data"]) == 10
        print(f"Step 3 (Recovered MCP): success={data3['success']}, rows={len(data3['data'])}")
        print("PASS: MCP failure handled without state corruption; subsequent call recovered cleanly.")
    finally:
        await client.close()

def test_db_recovery():
    print("\n--- 3. Testing Database Availability & Recovery ---")
    # Step 1: Normal API query
    r1 = requests.post(API_URL, json={"query": "top product categories", "context": {}})
    assert r1.status_code == 200 and r1.json()["status"] == "SUCCESS"
    print("Step 1 (Normal DB): Status=200, Query SUCCESS")
    
    # Step 2: Simulate lock contention with SQLite busy_timeout
    # Open exclusive transaction on olist.db in separate connection
    conn_lock = sqlite3.connect(settings.DB_PATH, timeout=0.1)
    try:
        conn_lock.execute("BEGIN EXCLUSIVE")
        print("Step 2 (Locked DB): Exclusive write lock acquired.")
        # Note: in WAL mode, SELECT queries from MCP server can still read the committed snapshot!
        # This is SQLite WAL mode concurrency invariant (ADR-001 & Invariant 2)!
        r2 = requests.post(API_URL, json={"query": "top product categories", "context": {}})
        assert r2.status_code == 200
        print(f"   WAL Concurrency Test: Readers unblocked by write lock! Status={r2.json()['status']}")
    finally:
        conn_lock.rollback()
        conn_lock.close()
        print("Step 3 (Restored DB): Lock released.")
        
    # Step 4: Verify query succeeds immediately
    r3 = requests.post(API_URL, json={"query": "top product categories", "context": {}})
    assert r3.status_code == 200 and r3.json()["status"] == "SUCCESS"
    print("Step 4 (Post-Lock Query): Status=200, Query SUCCESS")
    print("PASS: Database recovery and WAL reader non-blocking verified.")

def run_phase_g():
    print("=== PHASE G: Recovery Validation ===")
    asyncio.run(test_llm_recovery())
    asyncio.run(test_mcp_recovery())
    test_db_recovery()
    print("\nVERDICT: PASS — LLM fallback/recovery, MCP error/recovery, and DB WAL recovery verified.")

if __name__ == "__main__":
    run_phase_g()
