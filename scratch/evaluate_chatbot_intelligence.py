"""
Empirical Evaluation Harness for E-Commerce Sales Analytics Chatbot Intelligence.
Conducts read-only testing across all 25 capability dimensions.
"""

import asyncio
import json
import httpx
import re
import time
from backend.agents.fallback_agent import FallbackAgent
from backend.agents.parameter_resolver import ParameterResolver
from backend.core.validator import QueryPlanValidator
from backend.analytics.chart_selector import ChartSelector
from backend.analytics.result_composer import ResultComposer
from backend.analytics.insight_engine import InsightEngine

BASE_URL = "http://127.0.0.1:8000"

async def test_endpoint(query: str, context: dict = None, session_id: str = None) -> dict:
    async with httpx.AsyncClient(timeout=30.0) as client:
        payload = {"query": query}
        if context:
            payload["context"] = context
        if session_id:
            payload["session_id"] = session_id
        resp = await client.post(f"{BASE_URL}/api/chat/query", json=payload)
        return resp.json()

async def run_evaluation():
    results = {}
    print("--- 1. Testing Natural Language Variations ---")
    nl_concepts = {
        "revenue": [
            "What is total revenue?",
            "How much revenue did we generate?",
            "What's our sales revenue?",
            "Show me total sales revenue.",
            "How much money did the business make?"
        ],
        "orders": [
            "What is the number of orders?",
            "How many orders were placed?",
            "Total order count",
            "Show me order volume",
            "How many purchases were made?"
        ],
        "items": [
            "How many items were sold?",
            "Total items purchased",
            "Count of products sold",
            "What is total item volume?",
            "Number of units sold"
        ],
        "gmv": [
            "What is GMV?",
            "Show gross merchandise value",
            "Total gross transaction value",
            "GMV including freight",
            "What is the total value of all payments?"
        ],
        "reviews": [
            "What is the average review score?",
            "Customer review analysis",
            "How satisfied are customers?",
            "What is our average rating?",
            "Customer feedback scores"
        ],
        "delivery_time": [
            "What is average delivery time?",
            "How fast do orders arrive?",
            "Average days to deliver",
            "Delivery duration performance",
            "How long does shipping take?"
        ],
        "on_time_delivery": [
            "What percentage of orders were delivered on time?",
            "On-time delivery rate",
            "How many deliveries were punctual?",
            "Punctuality rate for shipments",
            "Deliveries completed before estimated date"
        ],
        "payment_methods": [
            "Payment method breakdown",
            "What payment methods do people use?",
            "Credit card vs boleto share",
            "Payment type distribution",
            "How do customers pay?"
        ],
        "categories": [
            "Top categories by revenue",
            "Best product categories",
            "Category sales ranking",
            "Which categories sell the most?",
            "Product category performance"
        ],
        "sellers": [
            "Top sellers by revenue",
            "Who are our best sellers?",
            "Highest earning sellers",
            "Rank sellers by sales",
            "Top performing merchants"
        ],
        "states": [
            "Delivery performance in SP",
            "How is delivery in Sao Paulo?",
            "Seller performance in Rio de Janeiro",
            "State level delivery delay",
            "Orders by customer state"
        ],
        "monthly_trends": [
            "Revenue by month",
            "Monthly sales trend",
            "Show me monthly orders",
            "Sales trajectory over time",
            "Monthly revenue breakdown"
        ]
    }

    nl_eval = {}
    for concept, queries in nl_concepts.items():
        concept_res = []
        for q in queries:
            t0 = time.time()
            res = await test_endpoint(q)
            lat = time.time() - t0
            plan = res.get("query_context", {}).get("plan", {})
            has_data = len(res.get("data", [])) > 0
            has_insight = bool(res.get("insight"))
            has_chart = bool(res.get("chart_config"))
            tool = plan.get("tool_name", res.get("query_context", {}).get("agent", "none"))
            concept_res.append({
                "query": q,
                "tool": tool,
                "has_data": has_data,
                "has_insight": has_insight,
                "has_chart": has_chart,
                "insight": res.get("insight"),
                "latency": round(lat, 3)
            })
        nl_eval[concept] = concept_res
    results["natural_language"] = nl_eval

    print("--- 2. Testing Semantic Distinction Pairs ---")
    semantic_pairs = [
        ("Revenue vs GMV", "What is total revenue?", "What is total GMV?"),
        ("Revenue excl vs incl freight", "Revenue excluding freight", "Revenue including freight"),
        ("Orders vs Items", "What is the number of orders?", "How many items were sold?"),
        ("Payment Value Share vs Transaction Share", "What percentage of payment value was credit card?", "What percentage of payment transactions were credit card?"),
        ("Delivery Time vs Delay", "What is average delivery time?", "What is average delivery delay?"),
        ("AOV vs Item Price", "What is average order value?", "What is the average item price?"),
        ("Top categories by revenue vs volume", "Top categories by revenue", "Top categories by order volume"),
        ("Top sellers by revenue vs delivery speed", "Top sellers by revenue", "Worst sellers by delivery speed")
    ]

    semantic_eval = []
    for pair_name, q1, q2 in semantic_pairs:
        r1 = await test_endpoint(q1)
        r2 = await test_endpoint(q2)
        p1 = r1.get("query_context", {}).get("plan", {})
        p2 = r2.get("query_context", {}).get("plan", {})
        t1, t2 = p1.get("tool_name"), p2.get("tool_name")
        args1, args2 = p1.get("arguments", {}), p2.get("arguments", {})
        semantic_eval.append({
            "pair": pair_name,
            "q1": q1,
            "tool1": t1,
            "args1": args1,
            "q2": q2,
            "tool2": t2,
            "args2": args2,
            "differentiated": (t1 != t2) or (args1 != args2)
        })
    results["semantic_pairs"] = semantic_eval

    print("--- 3. Testing Complex Multi-Tool Reasoning ---")
    multi_tool_queries = [
        "Compare category revenue with average category rating",
        "Compare monthly orders with monthly review scores",
        "Which sellers have high revenue and poor delivery performance?",
        "Compare state delivery performance with review scores"
    ]
    multi_eval = []
    for q in multi_tool_queries:
        res = await test_endpoint(q)
        data = res.get("data", [])
        sample_keys = list(data[0].keys()) if data else []
        multi_eval.append({
            "query": q,
            "has_data": bool(data),
            "keys": sample_keys,
            "insight": res.get("insight"),
            "chart_type": res.get("chart_config", {}).get("type") if res.get("chart_config") else None
        })
    results["multi_tool"] = multi_eval

    print("--- 4. Testing Conversational Context ---")
    # Multi-turn conversational flow
    turn1 = await test_endpoint("Show category revenue", session_id="eval-sess-1")
    p1 = turn1.get("query_context", {}).get("plan", {})
    turn2 = await test_endpoint("Only electronics", session_id="eval-sess-1")
    turn3 = await test_endpoint("Now top 5", session_id="eval-sess-1")
    results["conversational"] = {
        "turn1": {"q": "Show category revenue", "plan": p1, "insight": turn1.get("insight")},
        "turn2": {"q": "Only electronics", "plan": turn2.get("query_context", {}).get("plan", {}), "insight": turn2.get("insight")},
        "turn3": {"q": "Now top 5", "plan": turn3.get("query_context", {}).get("plan", {}), "insight": turn3.get("insight")}
    }

    print("--- 5. Testing Ambiguity Handling ---")
    ambiguous_queries = [
        "Show me sales",
        "Which products performed best?",
        "What's the best seller?",
        "Show me performance",
        "What is the most important category?",
        "How are we doing?"
    ]
    amb_eval = []
    for q in ambiguous_queries:
        res = await test_endpoint(q)
        amb_eval.append({
            "query": q,
            "assumptions": res.get("assumptions", []),
            "insight": res.get("insight"),
            "tool": res.get("query_context", {}).get("plan", {}).get("tool_name")
        })
    results["ambiguity"] = amb_eval

    print("--- 6. Testing Messy Human Language ---")
    messy_queries = [
        "gimme total rev",
        "how much did we sell",
        "top 5 cats",
        "which seller sucks at delivery",
        "show me sales pls",
        "orders last year??",
        "what payment do ppl use most",
        "best category lol",
        "rev by month",
        "how many products sold"
    ]
    messy_eval = []
    for q in messy_queries:
        res = await test_endpoint(q)
        messy_eval.append({
            "query": q,
            "success": bool(res.get("data")),
            "insight": res.get("insight"),
            "tool": res.get("query_context", {}).get("plan", {}).get("tool_name")
        })
    results["messy_language"] = messy_eval

    print("--- 7. Testing Hallucination & Impossible Questions ---")
    hallucination_queries = [
        "Why did customers choose this product?",
        "What was the marketing campaign ROI?",
        "Why did customers abandon carts?",
        "What was the company's profit?",
        "What will revenue be next month?",
        "Why did seller X lose customers?",
        "What is the customer age distribution?"
    ]
    hal_eval = []
    for q in hallucination_queries:
        res = await test_endpoint(q)
        hal_eval.append({
            "query": q,
            "insight": res.get("insight"),
            "agent": res.get("query_context", {}).get("agent"),
            "reason": res.get("query_context", {}).get("reason"),
            "refused_or_guarded": (
                res.get("query_context", {}).get("agent") == "CatalogGuard"
                or "outside the scope" in (res.get("insight") or "").lower()
                or "not tracked" in (res.get("insight") or "").lower()
                or "not supported" in (res.get("insight") or "").lower()
                or "refusal" in (res.get("query_context", {}).get("reason") or "").lower()
                or not res.get("data")
            )
        })
    results["hallucination"] = hal_eval

    with open("scratch/intelligence_evaluation_results.json", "w") as f:
        json.dump(results, f, indent=2)
    print("Intelligence evaluation complete. Results written to scratch/intelligence_evaluation_results.json")

if __name__ == "__main__":
    asyncio.run(run_evaluation())
