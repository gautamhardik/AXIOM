"""
Deep Conversational Analytical Reasoning Harness.
Tests Conversation A and Conversation B against the live chatbot API.
"""

import asyncio
import json
import httpx

BASE_URL = "http://127.0.0.1:8000"

async def run_conversation(name: str, session_id: str, turns: list[str]):
    print(f"\n==========================================")
    print(f"RUNNING: {name} (Session: {session_id})")
    print(f"==========================================")
    results = []
    async with httpx.AsyncClient(timeout=30.0) as client:
        for i, turn in enumerate(turns, 1):
            print(f"\n--- Turn {i}: '{turn}' ---")
            payload = {
                "query": turn,
                "session_id": session_id
            }
            resp = await client.post(f"{BASE_URL}/api/chat/query", json=payload)
            data = resp.json()
            plan = data.get("query_context", {}).get("plan", {})
            plans = data.get("query_context", {}).get("plans", [])
            agent = data.get("query_context", {}).get("agent")
            rows = len(data.get("data", []))
            chart = data.get("chart_type")
            insight = data.get("insight")
            assumptions = data.get("assumptions", [])
            
            print(f"Agent: {agent}")
            print(f"Tool Plan: {plan.get('tool_name') if plan else 'None'} | Args: {plan.get('arguments') if plan else '{}'}")
            print(f"Rows: {rows} | Chart: {chart}")
            print(f"Insight: {insight}")
            if assumptions:
                print(f"Assumptions: {assumptions}")
                
            results.append({
                "turn_index": i,
                "query": turn,
                "agent": agent,
                "plan": plan,
                "rows": rows,
                "chart": chart,
                "insight": insight,
                "sample_data": data.get("data", [])[:2]
            })
    return results

async def main():
    # Conversation A: Temporal / Metric / Entity Drill-Down
    turns_a = [
        "Show monthly revenue.",
        "What about orders?",
        "Only 2018.",
        "Compare it with 2017.",
        "Which month had the largest increase?",
        "What category drove that increase?",
        "Show me the comparison as a chart."
    ]
    res_a = await run_conversation("Conversation A (Temporal / Metric / Entity Drill-Down)", "deep-conv-a", turns_a)

    # Conversation B: Cross-Domain Root-Cause Investigation
    turns_b = [
        "Which categories have high revenue?",
        "Among those, which have poor ratings?",
        "Which sellers are responsible for those categories?",
        "Which of those sellers have slow delivery?"
    ]
    res_b = await run_conversation("Conversation B (Cross-Domain Root-Cause Investigation)", "deep-conv-b", turns_b)

    with open("scratch/complex_conversations_results.json", "w") as f:
        json.dump({"conversation_a": res_a, "conversation_b": res_b}, f, indent=2)
    print("\nResults written to scratch/complex_conversations_results.json")

if __name__ == "__main__":
    asyncio.run(main())
