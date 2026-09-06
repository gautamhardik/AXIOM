# System Architecture & Module Responsibilities

This document defines the final module boundaries, architectural responsibilities, and strict dependency rules.

## 1. Architectural Flow & Dependency Direction

The application follows a strictly unidirectional dependency flow. Business and analytical logic must never leak into API route handlers or frontend presentation components.

`
[ Frontend: Chat & Dashboard UI ]
                │
                ▼ (HTTP POST/GET JSON)
        [ API Layer: FastAPI ]
                │
                ▼
     [ ParameterResolver ]
                │
                ▼
         [ AgentRouter ]
          /           \
         ▼             ▼
    [ LLMAgent ]   [ FallbackAgent ]
         \             /
          ▼           ▼
        [ Canonical QueryPlan ]
                │
                ▼
      [ QueryPlanValidator ]
                │
                ▼
        [ MCP Client ]
                │
                ▼ (stdio JSON-RPC)
        [ Official MCP Server ]
                │
                ▼
        [ SQLite: olist.db ]
                │
                ▼ (Raw Structured Data)
        [ ResultComposer ]
                │
                ▼
        [ ChartSelector ]
                │
                ▼
    [ Canonical ChartSpec ]
         /              \
        ▼                ▼
 [ ChartBuilder ]   [ InsightEngine ]
        \                /
         ▼              ▼
       [ AgentResponse ]
                │
                ▼ (Returned to FastAPI)
        [ Frontend View ]
                │
                ▼ (Pin / Refresh)
   [ Dashboard Store & DiffEngine ]
`

---

## 2. Directory & Module Responsibilities

### ackend/api/
- **Responsibilities**: FastAPI application lifecycle, CORS, routing, HTTP request validation, and exception-to-HTTP mapping.
- **Routes**:
  - 
outes/chat.py: POST /api/chat (Receives query, invokes AgentRouter, returns structured AgentResponse).
  - 
outes/dashboard.py: GET /api/dashboard/pinned, POST /api/dashboard/pin, POST /api/dashboard/refresh/{id}, DELETE /api/dashboard/pin/{id}.
- **Strict Invariant**: Zero analytical computation or raw SQL permitted in this layer.

### ackend/agents/
- **Responsibilities**: Natural language understanding, parameter resolution, intent translation into canonical QueryPlan.
- **Modules**:
  - parameter_resolver.py: Deterministic resolver for dates, Brazilian states, entity limits, and category synonyms.
  - interface.py: Abstract Base Class ILLMAgent declaring sync def query(self, prompt: str, context: dict) -> AgentResponse.
  - llm_agent.py: Gemini-backed implementation with native tool calling, timeout handling, and fallback failover.
  - allback_agent.py: Zero-LLM deterministic keyword/regex parser that maps core questions to QueryPlans and always emits a bar chart.
  - gent_router.py: Selects LLMAgent or FallbackAgent based on AGENT_MODE=llm|fallback.

### ackend/models/
- **Responsibilities**: Pydantic v2 schemas defining application contracts.
- **Modules**:
  - query_plan.py: Canonical QueryPlan schema.
  - gent_response.py: Unified API response envelope (status, query, data, chart, lternative_chart, insight, ssumptions, query_context).
  - chart_spec.py: Intermediate ChartSpec representation.
  - dashboard_item.py: Pinned dashboard item model with diff metadata.

### ackend/core/
- **Responsibilities**: Configuration, logging, startup health checks, and query plan validation.
- **Modules**:
  - config.py: Settings (AGENT_MODE, GEMINI_API_KEY, TIMEOUT_SECONDS, database paths, bootstrap URLs).
  - alidator.py: QueryPlanValidator (verifies tools, parameter bounds, dates, states, categories before execution).
  - health.py: Startup MCP server list_tools() verification.

### ackend/mcp/
- **Responsibilities**: Official Python Model Context Protocol (MCP) server layer and unified async client.
- **Modules**:
  - server.py: Official MCP server over stdio transport. Exposes the 6 specialized analytical tools. Catches all errors and returns standardized envelopes.
  - client.py: Shared async MCP client used identically by LLMAgent and FallbackAgent.
  - 	ools/orders.py: get_order_trends.
  - 	ools/products.py: get_product_category_performance.
  - 	ools/sellers.py: get_seller_performance.
  - 	ools/reviews.py: get_customer_review_analysis (supports all 5 groupings: overall, month, state, seller, category).
  - 	ools/payments.py: get_payment_breakdown.
  - 	ools/delivery.py: get_delivery_performance.

### ackend/analytics/
- **Responsibilities**: Post-query data synthesis, deterministic multi-tool composition, shape-based visualization selection, and key insight generation.
- **Modules**:
  - 
esult_composer.py: Executes deterministic in-memory joins for multi-tool composition recipes A through D.
  - chart_selector.py: Implements the 8-level precedence tree based on data shape and unit compatibility.
  - chart_builder.py: Translates ChartSpec into complete Chart.js 4.x JSON configurations.
  - insight_engine.py: Generates the concise, single-sentence takeaway.

### ackend/dashboard/
- **Responsibilities**: Persistent storage of pinned charts and statistical change detection upon refresh.
- **Modules**:
  - store.py: SQLite-backed persistence (pinned_charts.db) storing queries, chart configs, and raw underlying tabular snapshots.
  - diff_engine.py: Epsilon-protected relative difference calculation, top-rank leader changes, Jaccard top-5 similarity, and explicit dded/
emoved entity tracking.

### ackend/db/
- **Responsibilities**: Dataset bootstrap, SQLite initialization, schema creation, and database connection pooling.
- **Modules**:
  - ootstrap.py: Dual-mirror automated archive download and SHA-256 integrity verification.
  - loader.py: Ingests CSVs into SQLite with WAL mode, creates indexes, and executes row count assertions.
  - connection.py: Manages SQLite connections with WAL mode and 5000ms busy timeout.
  - schema.sql: DDL for the 8 core tables + 1 translation lookup.

### rontend/
- **Responsibilities**: Clean analyst UI providing split-screen view:
  - Left Pane: Query input, preset query chips, Chart.js visualization card, one-sentence insight, assumption notes, Pin action, and alternative chart toggle.
  - Right Pane: Persistent dashboard grid with manual [Refresh] and [Remove] controls and statistical Diff Badges.
- **Modules**:
  - index.html: Semantic HTML5 layout.
  - pp.js: Vanilla JavaScript state and Chart.js instance lifecycle management (zero canvas memory leaks).
  - style.css: Clean, professional dark/light modern UI styling.
