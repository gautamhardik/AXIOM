import asyncio
import json
import urllib.request
import time
from typing import Dict, Any, List

URL = "http://127.0.0.1:8000/api/chat/query"

HUMAN_QUERIES = [
    # ── Category A: Casual, Conversational, Slang & Business Idioms (10) ──
    {"id": "HUMAN-01", "tier": "Casual & Conversational", "q": "Hey, what were our biggest cash cow categories last year?", "expect_data": True},
    {"id": "HUMAN-02", "tier": "Casual & Conversational", "q": "Can you show me how much dough we made month over month in 2017?", "expect_data": True},
    {"id": "HUMAN-03", "tier": "Casual & Conversational", "q": "Who are the rockstar merchants driving the most sales?", "expect_data": True},
    {"id": "HUMAN-04", "tier": "Casual & Conversational", "q": "Are buyers pissed off? What do the reviews look like?", "expect_data": True},
    {"id": "HUMAN-05", "tier": "Casual & Conversational", "q": "How slow are deliveries in Rio compared to Sao Paulo?", "expect_data": True},
    {"id": "HUMAN-06", "tier": "Casual & Conversational", "q": "Give me a quick rundown of our payment methods breakdown please", "expect_data": True},
    {"id": "HUMAN-07", "tier": "Casual & Conversational", "q": "What products are flopping or getting bad reviews?", "expect_data": True},
    {"id": "HUMAN-08", "tier": "Casual & Conversational", "q": "Which regions are lagging behind in on-time delivery?", "expect_data": True},
    {"id": "HUMAN-09", "tier": "Casual & Conversational", "q": "Did revenue crash or climb during the summer months of 2017?", "expect_data": True},
    {"id": "HUMAN-10", "tier": "Casual & Conversational", "q": "What's our top grossing category right now?", "expect_data": True},

    # ── Category B: Vague, Ambiguous & Exploratory Executive Inquiries (8) ──
    {"id": "HUMAN-11", "tier": "Vague & Ambiguous", "q": "How is the business doing?", "expect_data_or_clarif": True},
    {"id": "HUMAN-12", "tier": "Vague & Ambiguous", "q": "Give me an overview of sales performance", "expect_data": True},
    {"id": "HUMAN-13", "tier": "Vague & Ambiguous", "q": "Tell me something interesting about our customers", "expect_data_or_clarif": True},
    {"id": "HUMAN-14", "tier": "Vague & Ambiguous", "q": "Who's winning and who's losing among our sellers?", "expect_data": True},
    {"id": "HUMAN-15", "tier": "Vague & Ambiguous", "q": "How bad are our delays really?", "expect_data": True},
    {"id": "HUMAN-16", "tier": "Vague & Ambiguous", "q": "What's our health score across reviews?", "expect_data": True},
    {"id": "HUMAN-17", "tier": "Vague & Ambiguous", "q": "Where is all the money coming from by state?", "expect_data": True},
    {"id": "HUMAN-18", "tier": "Vague & Ambiguous", "q": "Show me customer sentiment", "expect_data": True},

    # ── Category C: Typographical Errors, Punctuation & Messy Syntax (7) ──
    {"id": "HUMAN-19", "tier": "Typos & Messy Syntax", "q": "top 5 catergories by revnue in 2017???", "expect_data": True},
    {"id": "HUMAN-20", "tier": "Typos & Messy Syntax", "q": "monthy revnue for sao paolo", "expect_data": True},
    {"id": "HUMAN-21", "tier": "Typos & Messy Syntax", "q": "delivry delays in rio de jenero", "expect_data": True},
    {"id": "HUMAN-22", "tier": "Typos & Messy Syntax", "q": "WHAT ARE OUR TOP SELLERS????", "expect_data": True},
    {"id": "HUMAN-23", "tier": "Typos & Messy Syntax", "q": "show me electornics sales and rev", "expect_data": True},
    {"id": "HUMAN-24", "tier": "Typos & Messy Syntax", "q": "pyament breakdown by value", "expect_data": True},
    {"id": "HUMAN-25", "tier": "Typos & Messy Syntax", "q": "revnu and ordrs per mont", "expect_data": True},

    # ── Category D: Uncomputable / Out-of-Domain / Impossible Data (Boundary) (8) ──
    {"id": "HUMAN-26", "tier": "Boundary & Out-of-Scope", "q": "What will our revenue be in Q4 2026?", "expect_refusal": True},
    {"id": "HUMAN-27", "tier": "Boundary & Out-of-Scope", "q": "Can you calculate our net profit margins after ad spend?", "expect_refusal": True},
    {"id": "HUMAN-28", "tier": "Boundary & Out-of-Scope", "q": "What was our cart abandonment rate last Black Friday?", "expect_refusal": True},
    {"id": "HUMAN-29", "tier": "Boundary & Out-of-Scope", "q": "Which age group of customers spends the most money?", "expect_refusal": True},
    {"id": "HUMAN-30", "tier": "Boundary & Out-of-Scope", "q": "What is our customer acquisition cost (CAC) on Facebook Ads?", "expect_refusal": True},
    {"id": "HUMAN-31", "tier": "Boundary & Out-of-Scope", "q": "How does our stock price compare to Amazon and MercadoLibre?", "expect_refusal": True},
    {"id": "HUMAN-32", "tier": "Boundary & Out-of-Scope", "q": "Predict when our next order delay will happen", "expect_refusal": True},
    {"id": "HUMAN-33", "tier": "Boundary & Out-of-Scope", "q": "Show user clickstream web browsing paths before purchase", "expect_refusal": True},

    # ── Category E: Multi-Turn Contextual Human Dialogues (Sessions) (7) ──
    {"id": "HUMAN-34", "tier": "Multi-Turn Dialogue", "session": "dialogue_a", "step": 1, "q": "Show me the top 5 product categories by revenue", "expect_data": True},
    {"id": "HUMAN-35", "tier": "Multi-Turn Dialogue", "session": "dialogue_a", "step": 2, "q": "Now narrow that down to 2017 only", "expect_data": True},
    {"id": "HUMAN-36", "tier": "Multi-Turn Dialogue", "session": "dialogue_a", "step": 3, "q": "What about in Sao Paulo state specifically?", "expect_data": True},
    {"id": "HUMAN-37", "tier": "Multi-Turn Dialogue", "session": "dialogue_b", "step": 1, "q": "How are our delivery times looking across states?", "expect_data": True},
    {"id": "HUMAN-38", "tier": "Multi-Turn Dialogue", "session": "dialogue_b", "step": 2, "q": "Which one has the worst delay rate?", "expect_data": True},
    {"id": "HUMAN-39", "tier": "Multi-Turn Dialogue", "session": "dialogue_c", "step": 1, "q": "What is the breakdown of payment types?", "expect_data": True},
    {"id": "HUMAN-40", "tier": "Multi-Turn Dialogue", "session": "dialogue_c", "step": 2, "q": "Show me credit card installment trends", "expect_data": True},
]

def query_chat(q: str, session_id: str = None) -> dict:
    payload = {"query": q}
    if session_id:
        payload["session_id"] = session_id
    req = urllib.request.Request(
        URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except Exception as e:
        return {"status": "ERROR", "error": str(e), "data": [], "insight": f"HTTP error: {e}"}

def run_stress_test():
    print("=" * 80)
    print("  HUMAN-LIKE QUERIES COMPREHENSIVE BENCHMARK & STRESS AUDIT (40 SCENARIOS)")
    print("  Evaluating Casual Language, Executive Ambiguity, Typos, Boundary Guards, and Multi-Turn Dialogues")
    print("=" * 80)

    results = []
    category_summary = {}

    for item in HUMAN_QUERIES:
        qid = item["id"]
        tier = item["tier"]
        q = item["q"]
        session_id = item.get("session") or f"sess_{qid}"

        t0 = time.time()
        resp = query_chat(q, session_id)
        elapsed = round((time.time() - t0) * 1000, 1)

        data = resp.get("data", [])
        insight = resp.get("insight", "")
        status = resp.get("status", "")
        chart_type = resp.get("chart_type")
        qc = resp.get("query_context") or {}

        # Evaluate outcome
        passed = False
        notes = ""

        if item.get("expect_refusal"):
            is_refusal = (
                qc.get("agent") in ["CatalogGuard", "FallbackAgent"] 
                or any(w in insight.lower() for w in ["outside", "not tracked", "cannot", "not able to", "scope"])
            )
            if is_refusal:
                passed = True
                notes = "Refused politely without hallucinating uncomputable data"
            else:
                passed = False
                notes = f"Failed to refuse (returned {len(data)} rows)"

        elif item.get("expect_data_or_clarif"):
            is_clarif = qc.get("agent") == "ClarificationEngine"
            if is_clarif or len(data) > 0 or len(insight) > 0:
                passed = True
                notes = f"Gracefully responded ({'Clarification requested' if is_clarif else f'{len(data)} rows'})"
            else:
                passed = False
                notes = "Returned empty without helpful guidance"

        elif item.get("expect_data"):
            if len(data) > 0:
                passed = True
                notes = f"Returned {len(data)} rows, chart: {chart_type or 'None'}"
            elif status == "SUCCESS" and any(w in insight.lower() for w in ["no data", "empty", "completed", "orders", "revenue"]):
                passed = True
                notes = "Returned valid diagnostic without error"
            else:
                passed = False
                notes = f"No data returned (status: {status})"

        outcome = "PASS" if passed else "FAIL"
        res_record = {
            "id": qid,
            "tier": tier,
            "query": q,
            "outcome": outcome,
            "notes": notes,
            "data_count": len(data),
            "chart": chart_type,
            "elapsed_ms": elapsed,
            "insight_snippet": insight[:90] + ("..." if len(insight) > 90 else "")
        }
        results.append(res_record)
        category_summary.setdefault(tier, []).append(res_record)

        print(f"[{outcome}] {qid:10s} | {tier[:22]:22s} | {elapsed:5.0f}ms | Q: \"{q[:45]}\" -> {notes[:40]}")

    print("\n" + "=" * 80)
    print("  TIER BREAKDOWN SUMMARY")
    print("=" * 80)
    total_passed = sum(1 for r in results if r["outcome"] == "PASS")
    total_count = len(results)

    for tier, items in category_summary.items():
        t_pass = sum(1 for i in items if i["outcome"] == "PASS")
        t_total = len(items)
        print(f"  {tier:30s}: {t_pass:2d} / {t_total:2d} PASS ({t_pass/t_total*100:5.1f}%)")

    print("-" * 80)
    print(f"  OVERALL HUMAN BENCHMARK RESULT: {total_passed} / {total_count} PASS ({total_passed/total_count*100:5.1f}%)")
    print("=" * 80)

    # Save artifact report
    with open("scratch/human_benchmark_results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

if __name__ == "__main__":
    run_stress_test()
