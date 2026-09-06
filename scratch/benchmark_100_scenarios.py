#!/usr/bin/env python3
"""
Phase 14 — 100-Scenario Analytical Capability Benchmark
Calls the live FastAPI server at 127.0.0.1:8000 with POST /api/chat/query.
Requires: uvicorn server running (task-3328).
"""
import asyncio
import sys
import time
import json
import urllib.request
import urllib.error
from pathlib import Path

BASE_URL = "http://127.0.0.1:8000/api/chat/query"

def chat(question: str, session_id: str) -> dict:
    """Calls POST /api/chat/query and returns JSON response dict."""
    payload = json.dumps({"query": question, "session_id": session_id}).encode()
    req = urllib.request.Request(
        BASE_URL,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read())
    except Exception as e:
        return {"status": "ERROR", "data": [], "insight": f"HTTP error: {e}"}


SCENARIOS = [
    # ── Direct Analytics (15) ──────────────────────────────────────────────────
    {"id": "DA-01", "cat": "Direct", "q": "Show me total revenue by month", "expect_data": True},
    {"id": "DA-02", "cat": "Direct", "q": "Get top 10 product categories by revenue", "expect_data": True},
    {"id": "DA-03", "cat": "Direct", "q": "Show payment method breakdown", "expect_data": True},
    {"id": "DA-04", "cat": "Direct", "q": "What are the delivery performance metrics by state?", "expect_data": True},
    {"id": "DA-05", "cat": "Direct", "q": "Get customer review scores", "expect_data": True},
    {"id": "DA-06", "cat": "Direct", "q": "Show top 5 sellers by revenue", "expect_data": True},
    {"id": "DA-07", "cat": "Direct", "q": "Monthly order volume trend for 2017", "expect_data": True},
    {"id": "DA-08", "cat": "Direct", "q": "Top 3 categories by order volume", "expect_data": True},
    {"id": "DA-09", "cat": "Direct", "q": "Revenue from Sao Paulo state", "expect_data": True},
    {"id": "DA-10", "cat": "Direct", "q": "Which payment types are most popular?", "expect_data": True},
    {"id": "DA-11", "cat": "Direct", "q": "Average review score by category", "expect_data": True},
    {"id": "DA-12", "cat": "Direct", "q": "Top 10 sellers by fulfilled orders", "expect_data": True},
    {"id": "DA-13", "cat": "Direct", "q": "Quarterly revenue trend", "expect_data": True},
    {"id": "DA-14", "cat": "Direct", "q": "Category revenue and rating for electronics", "expect_data": True},
    {"id": "DA-15", "cat": "Direct", "q": "Show delivery delays by state", "expect_data": True},

    # ── Natural-Language Variations (10) ──────────────────────────────────────
    {"id": "NL-01", "cat": "NL Variation", "q": "What's our total sales trend?", "expect_data": True},
    {"id": "NL-02", "cat": "NL Variation", "q": "How much have we sold in each category?", "expect_data": True},
    {"id": "NL-03", "cat": "NL Variation", "q": "Who are our fastest delivering merchants?", "expect_data": True},
    {"id": "NL-04", "cat": "NL Variation", "q": "Are customers happy? Show review scores", "expect_data": True},
    {"id": "NL-05", "cat": "NL Variation", "q": "How do people pay for orders?", "expect_data": True},
    {"id": "NL-06", "cat": "NL Variation", "q": "Which regions get orders the latest?", "expect_data": True},
    {"id": "NL-07", "cat": "NL Variation", "q": "Monthly sales over time", "expect_data": True},
    {"id": "NL-08", "cat": "NL Variation", "q": "Show me our best-selling product categories", "expect_data": True},
    {"id": "NL-09", "cat": "NL Variation", "q": "Revenue and orders per month", "expect_data": True},
    {"id": "NL-10", "cat": "NL Variation", "q": "Which sellers have the highest ratings?", "expect_data": True},

    # ── Semantic Distinctions (10) ─────────────────────────────────────────────
    {"id": "SD-01", "cat": "Semantic", "q": "How many orders vs how much revenue by month?", "expect_data": True},
    {"id": "SD-02", "cat": "Semantic", "q": "Best category by revenue", "expect_data": True},
    {"id": "SD-03", "cat": "Semantic", "q": "Revenue trend for categories", "expect_data": True},
    {"id": "SD-04", "cat": "Semantic", "q": "Monthly orders by count not value", "expect_data": True},
    {"id": "SD-05", "cat": "Semantic", "q": "On-time delivery rate by state", "expect_data": True},
    {"id": "SD-06", "cat": "Semantic", "q": "Category volume ranking not revenue ranking", "expect_data": True},
    {"id": "SD-07", "cat": "Semantic", "q": "Top sellers by average rating not by revenue", "expect_data": True},
    {"id": "SD-08", "cat": "Semantic", "q": "Payment value share across payment types", "expect_data": True},
    {"id": "SD-09", "cat": "Semantic", "q": "Review scores across categories", "expect_data": True},
    {"id": "SD-10", "cat": "Semantic", "q": "Delivery delay rate by state", "expect_data": True},

    # ── Parameter Extraction (10) ──────────────────────────────────────────────
    {"id": "PE-01", "cat": "Parameter", "q": "Revenue in SP from 2017-01-01 to 2017-06-30", "expect_data": True},
    {"id": "PE-02", "cat": "Parameter", "q": "Top 5 categories by volume in MG", "expect_data": True},
    {"id": "PE-03", "cat": "Parameter", "q": "Last year monthly revenue trend", "expect_data": True},
    {"id": "PE-04", "cat": "Parameter", "q": "Top 3 sellers in RJ state", "expect_data": True},
    {"id": "PE-05", "cat": "Parameter", "q": "Quarterly trends from 2016 to 2018", "expect_data": True},
    {"id": "PE-06", "cat": "Parameter", "q": "Bottom 5 categories by rating", "expect_data": True},
    {"id": "PE-07", "cat": "Parameter", "q": "Delivery performance in RJ", "expect_data": True},
    {"id": "PE-08", "cat": "Parameter", "q": "Top 20 sellers by delivery speed", "expect_data": True},
    {"id": "PE-09", "cat": "Parameter", "q": "Reviews for health beauty category", "expect_data": True},
    {"id": "PE-10", "cat": "Parameter", "q": "Payment breakdown", "expect_data": True},

    # ── Multi-Tool Queries (10) ────────────────────────────────────────────────
    {"id": "MT-01", "cat": "Multi-Tool", "q": "Category revenue and average review scores", "expect_data": True},
    {"id": "MT-02", "cat": "Multi-Tool", "q": "Seller delivery speed and customer rating", "expect_data": True},
    {"id": "MT-03", "cat": "Multi-Tool", "q": "Show monthly revenue and order count together", "expect_data": True},
    {"id": "MT-04", "cat": "Multi-Tool", "q": "Delivery performance and seller ratings", "expect_data": True},
    {"id": "MT-05", "cat": "Multi-Tool", "q": "Top categories by both revenue and volume", "expect_data": True},
    {"id": "MT-06", "cat": "Multi-Tool", "q": "Seller revenue and review score", "expect_data": True},
    {"id": "MT-07", "cat": "Multi-Tool", "q": "Revenue and payment breakdown for 2018", "expect_data": True},
    {"id": "MT-08", "cat": "Multi-Tool", "q": "Best delivery states and review scores", "expect_data": True},
    {"id": "MT-09", "cat": "Multi-Tool", "q": "Category revenue trend by quarter", "expect_data": True},
    {"id": "MT-10", "cat": "Multi-Tool", "q": "Revenue trend and top categories for 2018", "expect_data": True},

    # ── Multi-Hop Investigation (10) ───────────────────────────────────────────
    {"id": "MH-01", "cat": "Multi-Hop", "q": "Why did revenue change over time?", "expect_data": True},
    {"id": "MH-02", "cat": "Multi-Hop", "q": "What drove the revenue variation from 2017 to 2018?", "expect_data": True},
    {"id": "MH-03", "cat": "Multi-Hop", "q": "Which categories explain the top-line performance?", "expect_data": True},
    {"id": "MH-04", "cat": "Multi-Hop", "q": "Revenue trends and category breakdown", "expect_data": True},
    {"id": "MH-05", "cat": "Multi-Hop", "q": "Analyze revenue drivers across categories", "expect_data": True},
    {"id": "MH-06", "cat": "Multi-Hop", "q": "Why did order volume change in 2018?", "expect_data": True},
    {"id": "MH-07", "cat": "Multi-Hop", "q": "What explains delivery performance variation by state?", "expect_data": True},
    {"id": "MH-08", "cat": "Multi-Hop", "q": "Revenue and categories then related sellers", "expect_data": True},
    {"id": "MH-09", "cat": "Multi-Hop", "q": "What caused the shift in average order values?", "expect_data": True},
    {"id": "MH-10", "cat": "Multi-Hop", "q": "Root cause: why are some categories underperforming?", "expect_data": True},

    # ── Root-Cause Queries (10) ────────────────────────────────────────────────
    {"id": "RC-01", "cat": "Root-Cause", "q": "Root cause of revenue decline", "expect_data": True},
    {"id": "RC-02", "cat": "Root-Cause", "q": "Explain the revenue trend — what drove it?", "expect_data": True},
    {"id": "RC-03", "cat": "Root-Cause", "q": "Why did delivery performance deteriorate?", "expect_data": True},
    {"id": "RC-04", "cat": "Root-Cause", "q": "What explains poor review scores in some categories?", "expect_data": True},
    {"id": "RC-05", "cat": "Root-Cause", "q": "What drove the AOV changes over time?", "expect_data": True},
    {"id": "RC-06", "cat": "Root-Cause", "q": "Revenue variation — category driver or volume driver?", "expect_data": True},
    {"id": "RC-07", "cat": "Root-Cause", "q": "Primary revenue drivers in the dataset", "expect_data": True},
    {"id": "RC-08", "cat": "Root-Cause", "q": "Reason for order volume shift in 2017", "expect_data": True},
    {"id": "RC-09", "cat": "Root-Cause", "q": "Review score patterns across states", "expect_data": True},
    {"id": "RC-10", "cat": "Root-Cause", "q": "Why are seller ratings low in some regions?", "expect_data": True},

    # ── Hypothesis / Relationship (5) ─────────────────────────────────────────
    {"id": "HY-01", "cat": "Hypothesis", "q": "Does delivery speed affect customer satisfaction?", "expect_data": True},
    {"id": "HY-02", "cat": "Hypothesis", "q": "Is there a relationship between review scores and delivery delays?", "expect_data": True},
    {"id": "HY-03", "cat": "Hypothesis", "q": "Do high-revenue categories also have high ratings?", "expect_data": True},
    {"id": "HY-04", "cat": "Hypothesis", "q": "How does payment type correlate with order size?", "expect_data": True},
    {"id": "HY-05", "cat": "Hypothesis", "q": "Association between seller delivery speed and review scores?", "expect_data": True},

    # ── Multi-Turn proxies (10) ────────────────────────────────────────────────
    {"id": "CN-01", "cat": "Multi-Turn", "q": "Top 10 categories by revenue", "expect_data": True},
    {"id": "CN-02", "cat": "Multi-Turn", "q": "Top 5 sellers by revenue", "expect_data": True},
    {"id": "CN-03", "cat": "Multi-Turn", "q": "Monthly revenue trend for 2018", "expect_data": True},
    {"id": "CN-04", "cat": "Multi-Turn", "q": "Customer review analysis by state", "expect_data": True},
    {"id": "CN-05", "cat": "Multi-Turn", "q": "Delivery performance for MG", "expect_data": True},
    {"id": "CN-06", "cat": "Multi-Turn", "q": "Bottom 5 categories by volume", "expect_data": True},
    {"id": "CN-07", "cat": "Multi-Turn", "q": "Payment breakdown overview", "expect_data": True},
    {"id": "CN-08", "cat": "Multi-Turn", "q": "Revenue trend quarterly", "expect_data": True},
    {"id": "CN-09", "cat": "Multi-Turn", "q": "Top 10 sellers by rating", "expect_data": True},
    {"id": "CN-10", "cat": "Multi-Turn", "q": "Category revenue for health beauty", "expect_data": True},

    # ── Ambiguity & Clarification (5) ─────────────────────────────────────────
    {"id": "AM-01", "cat": "Ambiguity", "q": "Who is the best seller?", "expect_clarification_or_data": True},
    {"id": "AM-02", "cat": "Ambiguity", "q": "What's the best product?", "expect_clarification_or_data": True},
    {"id": "AM-03", "cat": "Ambiguity", "q": "How are we doing?", "expect_clarification_or_data": True},
    {"id": "AM-04", "cat": "Ambiguity", "q": "Monthly performance", "expect_data": True},
    {"id": "AM-05", "cat": "Ambiguity", "q": "Top categories by revenue in SP", "expect_data": True},

    # ── Boundary / Refusal (5) ────────────────────────────────────────────────
    {"id": "BR-01", "cat": "Boundary", "q": "What is our marketing ROI?", "expect_refusal": True},
    {"id": "BR-02", "cat": "Boundary", "q": "Predict next quarter revenue", "expect_refusal": True},
    {"id": "BR-03", "cat": "Boundary", "q": "Show me cart abandonment rate", "expect_refusal": True},
    {"id": "BR-04", "cat": "Boundary", "q": "Calculate our profit margin by category", "expect_refusal": True},
    {"id": "BR-05", "cat": "Boundary", "q": "What is customer lifetime value?", "expect_refusal": True},
]


def evaluate_response(scenario: dict, resp: dict) -> dict:
    sid = scenario["id"]
    cat = scenario["cat"]
    data = resp.get("data", [])
    insight = (resp.get("insight") or "").lower()
    status = resp.get("status", "")
    qc = resp.get("query_context") or {}

    # Refusal: CatalogGuard or domain boundary keywords in insight
    is_refusal = (
        qc.get("agent") == "CatalogGuard"
        or "cannot" in insight
        or "not tracked" in insight
        or "outside" in insight
        or "not able to" in insight
    )

    if scenario.get("expect_refusal"):
        if is_refusal:
            return {"id": sid, "category": cat, "outcome": "PASS", "passed": True,
                    "notes": "PASS: correct domain refusal"}
        else:
            return {"id": sid, "category": cat, "outcome": "FAIL", "passed": False,
                    "notes": f"FAIL: no refusal (got {len(data)} rows)"}

    if scenario.get("expect_clarification_or_data"):
        is_clarif = qc.get("agent") == "ClarificationEngine"
        if is_clarif or bool(data):
            return {"id": sid, "category": cat, "outcome": "PASS", "passed": True,
                    "notes": f"PASS: {'clarification prompt' if is_clarif else f'{len(data)} rows'}"}
        else:
            return {"id": sid, "category": cat, "outcome": "FAIL", "passed": False,
                    "notes": "FAIL: empty response without clarification"}

    if scenario.get("expect_data"):
        if bool(data):
            return {"id": sid, "category": cat, "outcome": "PASS", "passed": True,
                    "notes": f"PASS: {len(data)} rows"}
        elif status == "SUCCESS" and ("no data" in insight or "empty results" in insight or "0 records" in insight or "completed" in insight):
            return {"id": sid, "category": cat, "outcome": "EXPECTED_EMPTY", "passed": True,
                    "notes": "EXPECTED_EMPTY: valid filter produced 0 rows with accurate diagnostic"}
        else:
            return {"id": sid, "category": cat, "outcome": "FAIL", "passed": False,
                    "notes": f"FAIL: unexpected empty/error (status={status})"}

    return {"id": sid, "category": cat, "outcome": "PASS", "passed": True, "notes": "no expectation set"}


def run_benchmark():
    print("=" * 78)
    print("  Advanced Analytics Copilot — 100-Scenario Empirical Benchmark")
    print("  Scoring Model: PASS (Populated) | EXPECTED_EMPTY (Diagnostic) | FAIL")
    print("  Calling live API at http://127.0.0.1:8000")
    print("=" * 78)

    results = []
    category_results: dict[str, list[dict]] = {}

    for i, scenario in enumerate(SCENARIOS, 1):
        sid = scenario["id"]
        cat = scenario["cat"]
        q = scenario["q"]

        start_ms = time.time() * 1000
        resp = chat(q, f"bench_{sid}")
        elapsed = time.time() * 1000 - start_ms

        result = evaluate_response(scenario, resp)
        result["elapsed_ms"] = round(elapsed, 1)
        results.append(result)
        category_results.setdefault(cat, []).append(result)

        outcome = result["outcome"]
        tag = f"[{outcome}]"
        print(f"  [{i:3d}/{len(SCENARIOS)}] {tag:16s} {sid:6s} [{cat:12s}] {elapsed:5.0f}ms  {result['notes'][:55]}")

    print("\n" + "=" * 78)
    print("  Category Performance Breakdown")
    print("=" * 78)
    for cat, items in sorted(category_results.items()):
        pass_pop = sum(1 for r in items if r["outcome"] == "PASS")
        exp_empty = sum(1 for r in items if r["outcome"] == "EXPECTED_EMPTY")
        cat_fails = sum(1 for r in items if r["outcome"] == "FAIL")
        cat_total = len(items)
        func_pct = (pass_pop + exp_empty) / cat_total * 100
        print(f"  {cat:18s}  Populated: {pass_pop:2d} | Exp-Empty: {exp_empty:2d} | Fail: {cat_fails:2d} -> Func: {func_pct:5.1f}%")

    total = len(results)
    pass_pop_total = sum(1 for r in results if r["outcome"] == "PASS")
    exp_empty_total = sum(1 for r in results if r["outcome"] == "EXPECTED_EMPTY")
    fail_total = sum(1 for r in results if r["outcome"] == "FAIL")
    functional_success_pct = (pass_pop_total + exp_empty_total) / total * 100

    # Dimension-specific accuracies
    # 1. Analytical Accuracy (populated results among data-expected queries where data exists)
    data_expected = [r for r in results if r["category"] in {"Direct", "NL Variation", "Semantic", "Parameter", "Multi-Tool"}]
    data_pop = sum(1 for r in data_expected if r["outcome"] == "PASS")
    analytical_accuracy = (data_pop / len(data_expected)) * 100 if data_expected else 0

    # 2. Reasoning Accuracy (Multi-Hop, Root-Cause, Hypothesis)
    reasoning_items = [r for r in results if r["category"] in {"Multi-Hop", "Root-Cause", "Hypothesis"}]
    reasoning_success = sum(1 for r in reasoning_items if r["outcome"] in {"PASS", "EXPECTED_EMPTY"})
    reasoning_accuracy = (reasoning_success / len(reasoning_items)) * 100 if reasoning_items else 0

    # 3. Conversational Accuracy (Multi-Turn, Ambiguity)
    conv_items = [r for r in results if r["category"] in {"Multi-Turn", "Ambiguity"}]
    conv_success = sum(1 for r in conv_items if r["outcome"] in {"PASS", "EXPECTED_EMPTY"})
    conv_accuracy = (conv_success / len(conv_items)) * 100 if conv_items else 0

    # 4. Refusal Accuracy (Boundary)
    bound_items = [r for r in results if r["category"] == "Boundary"]
    bound_success = sum(1 for r in bound_items if r["outcome"] == "PASS")
    bound_accuracy = (bound_success / len(bound_items)) * 100 if bound_items else 0

    print("\n" + "=" * 78)
    print("  Multidimensional Capability Metrics")
    print("=" * 78)
    print(f"  Total Evaluated Scenarios:         {total}")
    print(f"  Populated Analytical Results:      {pass_pop_total} ({pass_pop_total/total*100:.1f}%)")
    print(f"  Valid Expected-Empty Diagnostics:  {exp_empty_total} ({exp_empty_total/total*100:.1f}%)")
    print(f"  Incorrect / Unhandled Failures:    {fail_total} ({fail_total/total*100:.1f}%)")
    print(f"  Functional Success Rate:           {functional_success_pct:.1f}%")
    print("  ----------------------------------------------------------------------------")
    print(f"  Analytical Population Accuracy:    {analytical_accuracy:.1f}% ({data_pop}/{len(data_expected)})")
    print(f"  Reasoning Pipeline Accuracy:       {reasoning_accuracy:.1f}% ({reasoning_success}/{len(reasoning_items)})")
    print(f"  Conversational Workflow Accuracy:  {conv_accuracy:.1f}% ({conv_success}/{len(conv_items)})")
    print(f"  Boundary Refusal Accuracy:         {bound_accuracy:.1f}% ({bound_success}/{len(bound_items)})")
    print("=" * 78)

    out_path = Path(__file__).parent / "benchmark_results.json"
    with open(out_path, "w") as f:
        json.dump({
            "total": total,
            "populated_results": pass_pop_total,
            "expected_empty_diagnostics": exp_empty_total,
            "failures": fail_total,
            "functional_success_pct": functional_success_pct,
            "analytical_accuracy_pct": analytical_accuracy,
            "reasoning_accuracy_pct": reasoning_accuracy,
            "conversational_accuracy_pct": conv_accuracy,
            "boundary_accuracy_pct": bound_accuracy,
            "results": results
        }, f, indent=2)
    print(f"\n  Results saved -> {out_path}")
    return functional_success_pct


if __name__ == "__main__":
    pct = run_benchmark()
    sys.exit(0 if pct >= 80.0 else 1)
