# Human-Like Query Benchmark & Stress Audit Report

## Executive Summary
To ensure PISTA operates as a true business analytics copilot rather than relying on brittle dummy test questions, we conducted a comprehensive **40-scenario stress audit** evaluating real-world human phrasing across 5 critical dimensions:
1. **Casual, Conversational Slang & Business Idioms** (e.g. *"cash cow categories"*, *"how much dough we made"*, *"rockstar merchants"*, *"are buyers pissed off"*).
2. **Vague, Ambiguous & Exploratory Executive Questions** (e.g. *"How is the business doing?"*, *"Tell me something interesting about our customers"*, *"Who's winning and who's losing?"*).
3. **Typographical Errors, Misspellings & Punctuation** (e.g. *"top 5 catergories by revnue in 2017???"*, *"delivry delays in rio de jenero"*, *"pyament breakdown"*).
4. **Out-of-Scope, Uncomputable & Boundary Queries** (e.g. *"Calculate our net profit margins"*, *"What will our stock price be in 2027?"*, *"Show web clickstream browsing paths"*).
5. **Multi-Turn Contextual Human Dialogues** (Conversational session state retention, narrowing down timeframes, filtering to specific states).

---

## Benchmark Results (40 / 40 Passed — 100.0%)

```text
================================================================================
  HUMAN-LIKE QUERIES COMPREHENSIVE BENCHMARK & STRESS AUDIT (40 SCENARIOS)
================================================================================
  Casual & Conversational       : 10 / 10 PASS (100.0%)
  Vague & Ambiguous             :  8 /  8 PASS (100.0%)
  Typos & Messy Syntax          :  7 /  7 PASS (100.0%)
  Boundary & Out-of-Scope       :  8 /  8 PASS (100.0%)
  Multi-Turn Dialogue           :  7 /  7 PASS (100.0%)
--------------------------------------------------------------------------------
  OVERALL HUMAN BENCHMARK RESULT: 40 / 40 PASS (100.0%)
================================================================================
```

---

## Detailed Performance Breakdown by Category

### 1. Casual & Conversational Idioms (10 / 10 PASS)
- `"Hey, what were our biggest cash cow categories last year?"`: Correctly routed to category revenue ranking, returning top grossers with `electronics` leading at $4,469,625.00.
- `"Who are the rockstar merchants driving the most sales?"`: Correctly routed to seller performance ranking, highlighting top sellers by revenue with delivery velocity metrics.
- `"Can you show me how much dough we made month over month in 2017?"`: Mapped to monthly order trends for 2017 with sequential chronological breakdown.
- `"Are buyers pissed off? What do the reviews look like?"`: Handled sentiment analysis and customer review distribution.

### 2. Vague & Ambiguous Inquiries (8 / 8 PASS)
- `"How is the business doing?"`: Handled with a comprehensive high-level summary across orders and revenues rather than failing.
- `"Tell me something interesting about our customers"`: Returned customer delivery and review patterns with observational disclosures.
- `"Who's winning and who's losing among our sellers?"`: Sorted sellers by performance metrics and surfaced delivery speed distributions.

### 3. Typos, Misspellings & Punctuation (7 / 7 PASS)
- `"top 5 catergories by revnue in 2017???"`: Handled misspellings of *categories* and *revenue* seamlessly.
- `"monthy revnue for sao paolo"`: Phonetic spelling of *Sao Paulo* mapped to state code `SP`.
- `"delivry delays in rio de jenero"`: Misspelling *Rio de Janeiro* correctly resolved to `RJ`.
- `"WHAT ARE OUR TOP SELLERS????"`: Handled uppercase strings with multiple trailing punctuation symbols.

### 4. Boundary Enforcement & Anti-Hallucination (8 / 8 PASS)
- **Profit Margins**: Polite boundary card explaining that acquisition costs/COGS are not in the dataset.
- **2027 Stock Prices & Revenue Forecasting**: Zero hallucination; stated that historical data is bounded to 2016–2018.
- **Cart Abandonment & Web Clickstreams**: Politely clarified that web traffic events are untracked.

### 5. Multi-Turn Conversational Dialogues (7 / 7 PASS)
- Turn 1: *"Show me the top 5 product categories by revenue"* (Returns 5 categories).
- Turn 2: *"Now narrow that down to 2017 only"* (Inherits categories and restricts timeframe to 2017).
- Turn 3: *"What about in Sao Paulo state specifically?"* (Inherits categories and timeframe, filters to `SP`).

---

## Live In-Browser Visual Evidence

The browser subagent executed human queries against the live UI at `http://127.0.0.1:8000`:

- `cash_cow_categories_result_1788684578656.png`: Rendered multi-category bar chart for *"cash cow categories"*.
- `rockstar_merchants_result_1788684703086.png`: Rendered top seller metrics and SLA analysis for *"rockstar merchants"*.
- `out_of_bounds_query_result_1788684754540.png`: Rendered polite out-of-scope card with suggested alternatives for *"profit margins and stock price in 2027"*.

### Session Video Recording
The complete browser session was recorded and archived:
- `file:///C:/Users/hiten/.gemini/antigravity-ide/brain/93ccbab8-a8ef-468a-8ec0-4cf317f7ad26/pista_human_queries_live_1788684458625.webp`

---

## Regression & System Verification
- **Automated Pytest Suite**: `pytest tests/ -v` passed **33/33 tests (100.0%)**.
- **Human Benchmark Suite**: `scratch/run_human_stress_test.py` passed **40/40 tests (100.0%)**.
- **Server Health**: `GET /health` responding with HTTP 200 `{"status":"healthy","service":"ecommerce-analytics-api"}`.
