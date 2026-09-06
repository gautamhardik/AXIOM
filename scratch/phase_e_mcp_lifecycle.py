import asyncio
import json
import psutil
import os
import sys
from backend.mcp.client import MCPClientManager

async def test_normal_lifecycle():
    print("\n--- 1. Testing Normal MCP Lifecycle (start -> init -> list_tools -> query -> shutdown) ---")
    client = MCPClientManager()
    await client.initialize()
    tools = await client.list_tools()
    assert len(tools.tools) == 6
    res = await client.call_tool("get_order_trends", {"metric": "revenue", "group_by": "month"})
    assert res and len(res.content) > 0
    parsed = json.loads(res.content[0].text)
    assert parsed.get("success") is True
    await client.close()
    print("PASS: Normal lifecycle executed and cleanly terminated.")

async def test_restart_lifecycle():
    print("\n--- 2. Testing Restart Lifecycle (5 consecutive start -> query -> close cycles) ---")
    for i in range(1, 6):
        client = MCPClientManager()
        await client.initialize()
        res = await client.call_tool("get_payment_breakdown", {})
        parsed = json.loads(res.content[0].text)
        assert parsed.get("success") is True
        await client.close()
        print(f"   Cycle {i}/5 completed successfully.")
    print("PASS: 5 restart cycles completed without pipe leaks or hangs.")

async def test_mcp_failure_handling():
    print("\n--- 3. Testing MCP Failure & Error Boundary Handling ---")
    client = MCPClientManager()
    await client.initialize()
    try:
        # A. Invalid parameters (should return RFC-compliant INVALID_INPUT)
        res1 = await client.call_tool("get_seller_performance", {"limit": -10})
        parsed1 = json.loads(res1.content[0].text)
        assert parsed1.get("success") is False
        assert parsed1.get("error", {}).get("code") == "INVALID_INPUT"
        print("   PASS: Malformed limit safely returned INVALID_INPUT envelope.")

        # B. Simulated timeout
        try:
            # Short timeout to simulate hung tool
            await asyncio.wait_for(client.call_tool("get_order_trends", {"metric": "revenue", "group_by": "month"}), timeout=0.00001)
        except asyncio.TimeoutError:
            print("   PASS: Tool timeout cleanly raised TimeoutError without crashing client process.")
            
        # C. Subsequent request recovery
        res2 = await client.call_tool("get_order_trends", {"metric": "revenue", "group_by": "month"})
        parsed2 = json.loads(res2.content[0].text)
        assert parsed2.get("success") is True
        print("   PASS: Subsequent request recovered and succeeded immediately after simulated timeout.")
    finally:
        await client.close()

def check_process_hygiene():
    print("\n--- 4. Process Hygiene Check (Checking for leaked zombie Python child processes) ---")
    current_proc = psutil.Process(os.getpid())
    children = current_proc.children(recursive=True)
    print(f"Active child processes under test process: {len(children)}")
    assert len(children) == 0, f"Leaked child processes detected: {children}"
    print("PASS: 0 orphan/leaked child processes found.")

def run_phase_e():
    print("=== PHASE E: MCP Process Lifecycle & Teardown Verification ===")
    asyncio.run(test_normal_lifecycle())
    asyncio.run(test_restart_lifecycle())
    asyncio.run(test_mcp_failure_handling())
    check_process_hygiene()
    print("\nVERDICT: PASS — MCP lifecycle, restarts, failure envelopes, and process hygiene verified.")

if __name__ == "__main__":
    run_phase_e()
