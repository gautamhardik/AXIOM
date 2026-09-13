# FROZEN SPECIFICATION

This document is authoritative for project requirements. Do not silently change requirements. If implementation conflicts with this document, report the conflict instead of inventing a new behavior.

# Implementation Plan (v6 - 10/10 Gold Standard) - E-Commerce Sales Analytics Chatbot

This is the **frozen, 10/10 production specification**. It closes all theoretical and implementation-level edge cases:
1. **Bootstrap Dual-Mirror Protocol with SHA-256 verification and row assertions**.
2. **SQLite Production Concurrency Engine** (`WAL` mode, `busy_timeout = 5000ms`, `check_same_thread=False`).
3. **Exact Category Synonym Normalization Dictionary** (mapping `"electronics"` and informal terms to English translation keys).
4. **Chart.js Memory & Canvas Lifecycle Management** (guaranteed zero ghost tooltips/leaks).
5. **Automated Submission Verification CLI (`scripts/verify_submission.py`)** running the 10-query test suite with a formatted CLI report.

---

## 1. System Architecture

```mermaid
graph TD
    User([Browser / Analyst]) <--> UI[Frontend: Chat + Pinnable Dashboard]
    UI <--> API[FastAPI Web Server: /api/chat & /api/dashboard]
    
    subgraph Health & Startup
        API --> MCPHealthCheck[Startup Health Check: list_tools verification]
    end

    subgraph Planning & Validation Layer
        API --> ParamResolver[ParameterResolver: Date/State/Category Synonyms]
        ParamResolver --> AgentRouter{AGENT_MODE}
        AgentRouter -->|llm| LLMAgent[LLMAgent: Gemini Tool-Calling + Timeout]
        AgentRouter -->|fallback| FallbackAgent[FallbackAgent: Deterministic Keyword/Regex Parser]
        LLMAgent -.->|Timeout / Unavailable| FallbackAgent
        LLMAgent & FallbackAgent --> QueryPlan[Canonical QueryPlan]
        QueryPlan --> QueryPlanValidator[QueryPlanValidator: Bounds, Types, Filters]
    end

    subgraph MCP Client & Server Layer
        QueryPlanValidator --> MCPClient[Unified MCP Client]
        MCPClient <-->|stdio / JSON-RPC| MCPServer[Official Python MCP Server]
        MCPServer --> ToolOrders[get_order_trends]
        MCPServer --> ToolProd[get_product_category_performance]
        MCPServer --> ToolSeller[get_seller_performance]
        MCPServer --> ToolReview[get_customer_review_analysis]
        MCPServer --> ToolPay[get_payment_breakdown]
        MCPServer --> ToolDeliv[get_delivery_performance]
        ToolOrders & ToolProd & ToolSeller & ToolReview & ToolPay & ToolDeliv --> DB[(SQLite: olist.db WAL Mode)]
    end

    subgraph Analytics & Response Synthesis
        MCPClient --> RawData[Raw Structured MCP Outputs]
        RawData --> ResultComposer[ResultComposer: Deterministic Recipes A-D]
        ResultComposer --> ChartSelector[ChartSelector: 8-Level Precedence & Unit Awareness]
        ChartSelector --> ChartSpec[Canonical ChartSpec & Alternative ChartSpec]
        ChartSpec --> ChartBuilder[ChartBuilder: Chart.js 4.x Config Generator]
        ResultComposer --> InsightEngine[InsightEngine: Single-Sentence Key Takeaway]
        ChartBuilder & InsightEngine --> AgentResponse[AgentResponse with Data + Primary/Alt Charts]
        AgentResponse --> API
    end

    subgraph Persistence & Diff Engine
        API <--> DashStore[(SQLite: pinned_charts.db)]
        DashStore <--> DiffEngine[DiffEngine: Epsilon & Added/Removed Entity Diff Detector]
    end
```

---

## 2. Dataset Bootstrap & Zero-Manual-Step Deployment

### Dual-Mirror Bootstrap Protocol
To guarantee `docker compose up` starts with **zero manual steps** without requiring Kaggle CLI credentials:
1. **Tier 1 (Local mount)**: Check if `./data/*.csv` files exist.
2. **Tier 2 (Pinned Mirror Fetch)**:
   - Primary: `https://raw.githubusercontent.com/olist/brazilian-ecommerce/master/data.zip`
   - Fallback: Direct public cloud release archive bundled in repository or verified unauthenticated release mirror.
3. **Integrity Gate**:
   - Computes SHA-256 hash upon download.
   - If mismatch occurs, raises `DatasetIntegrityError` and aborts before touching SQLite.
4. **Row Count Assertion Verification (`backend/db/loader.py`)**:
   - `orders`: $99,441 \pm 10$ rows
   - `order_items`: $112,650 \pm 10$ rows
   - `order_reviews`: $99,224 \pm 10$ rows
   - `products`: $32,951 \pm 10$ rows
   - Writes `./data/BOOTSTRAP_COMPLETE`.

---

## 3. SQLite Concurrency & Analytical Grain Rules

### SQLite Production Engine Settings
To prevent SQLite concurrency lockouts between FastAPI and the MCP Server subprocess:
```python
conn = sqlite3.connect("data/olist.db", check_same_thread=False, timeout=5.0)
conn.execute("PRAGMA journal_mode = WAL;")
conn.execute("PRAGMA synchronous = NORMAL;")
conn.execute("PRAGMA busy_timeout = 5000;")
conn.execute("PRAGMA cache_size = -64000;") # 64MB memory cache
```

### Analytical Grain Rules & Pre-Aggregation
- **Revenue**: order-item grain (`order_items`)
- **Order volume**: order grain (`orders`)
- **Payment value**: payment-record grain (`order_payments`)
- **Review score**: review-record grain (`order_reviews`)
- **Delivery**: delivered-order grain (`orders`)

> **Join Invariant**: Multi-table relationships are aggregated in isolated CTEs or subqueries **before** joining. No Cartesian multiplication permitted.

### Global Canonical Metric Invariants
1. **Global Revenue Rule**: Across **all** tools and analytical queries:
   $$\text{Revenue} = \sum (\text{order\_items.price}) \quad \text{WHERE orders.order\_status = 'delivered'}$$
2. **GMV**: $\sum (\text{order\_items.price} + \text{order\_items.freight\_value}) \quad \text{WHERE orders.order\_status = 'delivered'}$.
3. **Order Volume**: $\text{COUNT(DISTINCT orders.order\_id)} \quad \text{WHERE orders.order\_status = 'delivered'}$.
4. **Review Deduplication**: Native review record grain without silent deduplication.
5. **Delivery Invariant**: Delivered orders only (`order_status = 'delivered'`, actual and estimated dates non-null).
6. **Payment Share**: Share of **payment value** ($\% = \frac{\sum \text{value}_{\text{type}}}{\sum \text{value}_{\text{all}}} \times 100$).

---

## 4. MCP Server Layer & Startup Health Check

### FastAPI Startup Health Check
During FastAPI lifespan initialization:
1. Spawns MCP client subprocess.
2. Calls `list_tools()` and verifies all core tools are present:
   `get_order_trends`, `get_product_category_performance`, `get_seller_performance`, `get_customer_review_analysis`, `get_payment_breakdown`, `get_delivery_performance`, and `execute_semantic_query` (Phase 3 Semantic Engine).
3. If unhealthy, sets app status to `MCP_UNAVAILABLE` and returns structured JSON errors.

### The MCP Tool Contracts
All tools return:
```json
{
  "success": true,
  "data": [],
  "metadata": { "row_count": 12, "filters_applied": {}, "metric_definitions": {} }
}
```
Or error:
```json
{
  "success": false,
  "data": null,
  "error": { "code": "INVALID_INPUT", "message": "..." },
  "metadata": {}
}
```

1. **`get_order_trends`**: `metric` ("revenue" | "orders" | "both"), `group_by` ("month" | "quarter" | "year"), `from_date`, `to_date`, `state`.
2. **`get_product_category_performance`**: `limit` (default 10), `sort_by` ("revenue" | "volume" | "items" | "rating" | "freight"), `sort_order` ("desc" | "asc"), `categories` (list).
3. **`get_seller_performance`**: `limit` (10 to 100), `state` (optional), `sort_by` ("revenue" | "orders" | "rating" | "delivery_speed"), `sort_order` ("desc" | "asc").
4. **`get_customer_review_analysis`**: `group_by` ("overall" | "month" | "state" | "seller" | "category"), `categories`, `seller_ids`, `state`, `from_date`, `to_date`.
5. **`get_payment_breakdown`**: `from_date`, `to_date`, `payment_types`. Returns value shares, total values, transaction counts.
6. **`get_delivery_performance`**: `group_by` ("state" | "month"), `state`, `sort_by` ("on_time_rate" | "avg_delay" | "avg_delivery_days"), `sort_order` ("asc" | "desc"). Delivered orders only.

---

## 5. Parameter Resolver & Synonym Normalization

### Complete Category Synonym Dictionary
`backend/agent/parameter_resolver.py` normalizes informal colloquial terms into canonical English translation keys:
- `"electronics"` $\rightarrow$ `["computers_accessories", "electronics", "telephony"]`
- `"appliances"` $\rightarrow$ `["home_appliances", "small_appliances", "home_appliances_2"]`
- `"furniture"` $\rightarrow$ `["furniture_decor", "bed_bath_table", "office_furniture"]`
- `"fashion"` $\rightarrow$ `["fashion_bags_accessories", "fashion_shoes"]`
- Date patterns: `"last year"` $\rightarrow$ 2017-01-01 to 2017-12-31; `"first half of 2017"` $\rightarrow$ 2017-01-01 to 2017-06-30.
- State mappings: `"São Paulo"` $\rightarrow$ `"SP"`, `"Rio de Janeiro"` $\rightarrow$ `"RJ"`.
- Default: If no dates specified $\rightarrow$ explicit assumption: `"No date range specified. Defaulted to full dataset (2016-2018)."`.

---

## 6. Deterministic Multi-Tool Composition Recipes

### `ResultComposer` Recipes:
- **Recipe A (Category Volume vs. Reviews)**: Top 5 categories by order volume joined with category-grouped review analysis.
- **Recipe B (Monthly Orders & Review Scores)**: Monthly order volume joined with monthly average review rating.
- **Recipe C (Seller Delivery Speed vs. Ratings - Correlation)**: Top 50 active sellers joined with seller-level ratings. Minimum $N \ge 10$ guardrail enforced.
- **Recipe D (State Delivery Delay vs. Review Score)**: State delivery performance joined with state-level review ratings.

---

## 7. Data-Driven Chart Selection & Incompatible Unit Policy

### 8-Level Strict Precedence Tree
1. **Score Distribution (1–5 stars)** $\rightarrow$ **Stacked Horizontal Bar**
2. **Part-to-Whole** (Shares summing to 100%, cardinality $\le 8$) $\rightarrow$ **Donut Chart**
3. **Two Continuous Variables per Entity** ($N \ge 10$) $\rightarrow$ **Scatter Plot**
4. **Temporal Dimension + Two Continuous Measures** $\rightarrow$ **Dual-Axis Line Chart**
5. **Temporal Dimension + Single Continuous Measure** $\rightarrow$ **Line Chart**
6. **Ranked Entity List** $\rightarrow$ **Horizontal Bar** (DESC for top/highest; ASC for worst/lowest)
7. **Discrete Category Comparison (Compatible Units)** $\rightarrow$ **Vertical Bar**
8. **Categorical Dimension + Incompatible Unit Measures / Ambiguous** $\rightarrow$ **Primary Chart + Alternative Chart** (toggleable).

---

## 8. Frontend Canvas Lifecycle Management

In `frontend/app.js`, chart memory leaks and ghost hover tooltips are eliminated by strict instance management:
```javascript
const chartRegistry = new Map();

function renderChart(canvasId, config) {
  if (chartRegistry.has(canvasId)) {
    chartRegistry.get(canvasId).destroy();
    chartRegistry.delete(canvasId);
  }
  const ctx = document.getElementById(canvasId).getContext('2d');
  const chart = new Chart(ctx, config);
  chartRegistry.set(canvasId, chart);
  return chart;
}
```

---

## 9. Pinnable Dashboard & Epsilon Diff Engine

### Diff Engine Math:
$$\text{Threshold } \epsilon = 1e-4$$
$$\Delta_{rel} = \begin{cases}
0 & \text{if } |\text{old}| < \epsilon \text{ and } |\text{new}| < \epsilon \\
\frac{|\text{new} - \text{old}|}{\max(|\text{old}|, 1.0)} & \text{if } |\text{old}| < \epsilon \text{ and } |\text{new}| \ge \epsilon \\
\left| \frac{\text{new} - \text{old}}{\text{old}} \right| & \text{otherwise}
\end{cases}$$
Significant if $\Delta_{rel} \ge 0.05$, or #1 rank changes, or Jaccard similarity of Top 5 $< 0.8$, or share shifts $\ge 5.0$ percentage points. Tracks explicit `added` and `removed` entities.

---

## 10. Automated Verification Script (`scripts/verify_submission.py`)

A standalone CLI test script that starts the backend and verifies all 10 sample queries, printing a clean pass/fail summary matrix:
- Query 1: Monthly revenue 2017 $\rightarrow$ `line`
- Query 2: Top product categories $\rightarrow$ `horizontal_bar`
- Query 3: Worst delivery states $\rightarrow$ `horizontal_bar` (ASC)
- Query 4: Credit card vs boleto share $\rightarrow$ `donut`
- Query 5: Top 10 sellers in São Paulo $\rightarrow$ `horizontal_bar` (`state: SP`)
- Query 6: Electronics review distribution $\rightarrow$ `stacked_horizontal_bar`
- Query 7: Top 5 categories volume vs reviews $\rightarrow$ `ambiguous` (Primary + Alternative)
- Query 8: Monthly orders & reviews 2017 $\rightarrow$ `dual_axis_line`
- Query 9: Delivery speed vs reviews $\rightarrow$ `scatter` ($N \ge 10$)
- Query 10: State delay vs reviews $\rightarrow$ `ambiguous` (Primary + Alternative)
- Guardrails: Stock prices refusal, Demographics refusal, Empty result notice.

---

## 11. Final Deliverables

- [x] **`docker-compose.yml`** & **`Dockerfile`**: One command (`docker compose up`) builds SQLite, starts MCP server and FastAPI web app on port 8000.
- [x] **`.env.example`**: `AGENT_MODE=llm`, `GEMINI_API_KEY=`, `TIMEOUT_SECONDS=15`.
- [x] **Complete Automated Tests**: Contract tests, SQL ground-truth comparisons, and `verify_submission.py`.
- [x] **Comprehensive README.md**: Setup, 5-query walkthrough, and design decisions.
