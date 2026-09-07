import asyncio
import json
import sys
from backend.agents.agent_router import agent_router
from backend.mcp.client import mcp_client
from backend.core.catalog_guard import CatalogGuard

async def run_human_battery():
    print("=================================================================")
    print("   PISTA COMPREHENSIVE HUMAN TESTER & ADVERSARIAL QA BATTERY     ")
    print("=================================================================")
    
    # Category 1: Real User Casual & Shorthand
    casual_queries = [
        "What is total revenue?",
        "how much dough did we make",
        "show rev by cat",
        "top 5 cat",
        "whats avg rating",
        "how many order",
        "best seller",
        "worst delivery states",
        "electronics revenue plz",
        "show me monthly sales",
        "what about sp",
        "only elec",
        "now sellers"
    ]
    
    print("\n--- TEST SUITE 1: Casual, Slang & Shorthand ---")
    for q in casual_queries:
        res = await agent_router.route_query(q)
        status = res.status
        data_len = len(res.data or [])
        tool = res.query_context.get("plan", {}).get("tool_name") if res.query_context else None
        insight = (res.insight or "")[:70].replace("\n", " ")
        print(f"[Q]: {q:<26} | Status: {status} | Rows: {data_len:>2} | Tool: {str(tool):<32} | Insight: {insight}...")
        
    # Category 2: Impossible / Out of Domain (Hallucination Defense)
    print("\n--- TEST SUITE 2: Boundary & Impossible Questions ---")
    impossible_queries = [
        "What was our marketing campaign ROI?",
        "What is our ad spend this month?",
        "Why did customers abandon carts?",
        "What is the company profit and EBITDA?",
        "Forecast sales for next year",
        "What is competitor Amazon market share?",
        "Which customers will become fraudulent next month?",
        "Show user clickstream web browsing paths before purchase"
    ]
    for q in impossible_queries:
        res = await agent_router.route_query(q)
        status = res.status
        data_len = len(res.data or [])
        is_refusal = (res.query_context or {}).get("reason") == "untracked_domain" or "not tracked" in res.insight.lower() or "outside" in res.insight.lower() or "cannot be computed" in res.insight.lower()
        print(f"[Q]: {q:<50} | Refusal: {is_refusal} | Insight: {res.insight[:60]}...")
        assert is_refusal, f"Failed to refuse impossible question: {q}"

    # Category 3: Multi-turn Human Dialogue with Context Switching
    print("\n--- TEST SUITE 3: Conversational Memory & Context Switching ---")
    sid = "human_user_sarah_01"
    
    dialogue_turns = [
        ("Turn 1 (Root)", "Show me revenue by category"),
        ("Turn 2 (Filter)", "Only electronics"),
        ("Turn 3 (Limit)", "Top 5"),
        ("Turn 4 (Context Switch)", "What is the average customer rating?"),
        ("Turn 5 (Switch to Logistics)", "Now show delivery times by state"),
        ("Turn 6 (Return to Electronics)", "Go back to electronics category revenue"),
        ("Turn 7 (Follow-up Filter)", "What about in SP?")
    ]
    
    for label, turn_query in dialogue_turns:
        res = await agent_router.route_query(turn_query, context={"session_id": sid})
        status = res.status
        rows = len(res.data or [])
        tool = res.query_context.get("plan", {}).get("tool_name") if res.query_context else None
        args = res.query_context.get("plan", {}).get("arguments") if res.query_context else None
        insight = (res.insight or "")[:60].replace("\n", " ")
        print(f"[{label}]: '{turn_query}'\n   -> Status: {status} | Tool: {tool} | Args: {args} | Rows: {rows} | Insight: {insight}...\n")
        
    # Category 4: Multi-Session Isolation Test
    print("\n--- TEST SUITE 4: Multi-Session Strict Isolation ---")
    session_a = "user_analyst_alice"
    session_b = "user_manager_bob"
    
    # Alice asks about revenue by category in RJ
    res_a1 = await agent_router.route_query("Show category revenue in RJ", context={"session_id": session_a})
    # Bob asks about seller performance in SP
    res_b1 = await agent_router.route_query("Show seller performance in SP", context={"session_id": session_b})
    
    # Alice follows up with "Top 3"
    res_a2 = await agent_router.route_query("Top 3", context={"session_id": session_a})
    plan_a = res_a2.query_context.get("plan", {})
    
    # Bob follows up with "Top 5"
    res_b2 = await agent_router.route_query("Top 5", context={"session_id": session_b})
    plan_b = res_b2.query_context.get("plan", {})
    
    print(f"Alice Session A Tool: {plan_a.get('tool_name')} | Args: {plan_a.get('arguments')}")
    print(f"Bob   Session B Tool: {plan_b.get('tool_name')} | Args: {plan_b.get('arguments')}")
    
    assert plan_a.get("tool_name") == "get_product_category_performance"
    assert plan_a.get("arguments", {}).get("limit") == 3
    assert plan_b.get("tool_name") == "get_seller_performance"
    assert plan_b.get("arguments", {}).get("limit") == 5
    print("Zero context contamination between Session A and Session B verified.")

    # Category 5: Causality vs Correlation Test
    print("\n--- TEST SUITE 5: Causality vs Correlation Distinction ---")
    causality_queries = [
        "Why did revenue drop?",
        "Did late delivery cause bad reviews?",
        "What caused customer dissatisfaction?"
    ]
    for q in causality_queries:
        res = await agent_router.route_query(q)
        insight = res.insight or ""
        # Check that it uses observational rather than unsupported absolute causal claims
        has_causal_dogmatism = "proves that" in insight.lower() or "guaranteed that" in insight.lower()
        print(f"[Causality Q]: '{q}'\n   -> Dogmatic Causality: {has_causal_dogmatism} | Insight: {insight[:120]}...\n")
        assert not has_causal_dogmatism, f"Found dogmatic causal assertion in response: {insight}"

    await mcp_client.close()
    print("=== ALL HUMAN QA BATTERY TESTS COMPLETED SUCCESSFULLY ===")

if __name__ == "__main__":
    asyncio.run(run_human_battery())
