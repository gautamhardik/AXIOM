# Architectural Decision Records (ADRs)

This log records foundational architectural decisions. Future modifications or additions must be appended here with rationale.

---

### ADR-001
- **Title**: Use of SQLite as Analytics Database Engine
- **Decision**: Ingest the 8 Olist tables and 1 category translation CSV into a local SQLite database (olist.db) with Write-Ahead Logging (WAL) enabled and busy timeout set to 5000ms.
- **Reason**: The dataset is ~100MB (~100,000 orders). SQLite runs fully in-process, requires zero external services, enables single-command Docker deployment (docker compose up), and provides millisecond analytical query execution with proper indexing.
- **Status**: Accepted.

---

### ADR-002
- **Title**: FastAPI Backend Server
- **Decision**: Use Python 3.11+ with FastAPI and Uvicorn as the primary web application framework.
- **Reason**: High-performance asynchronous execution, native OpenAPI generation, automatic Pydantic v2 validation, and clean integration with Python's official mcp SDK.
- **Status**: Accepted.

---

### ADR-003
- **Title**: Official Python MCP SDK for Analytical Tools
- **Decision**: Expose all database operations via an official Model Context Protocol (MCP) server using @modelcontextprotocol/sdk / Python mcp over stdio transport.
- **Reason**: Explicitly mandated by the assignment specification. Decouples the tool layer cleanly from the agent layer and ensures zero unhandled exceptions crash the agent.
- **Status**: Accepted.

---

### ADR-004
- **Title**: Native Tool Calling via Google Gemini with Fallback Failover
- **Decision**: Use Gemini 2.5 Flash / OpenAI-compatible native tool calling for LLMAgent, backed by a configurable timeout (TIMEOUT_SECONDS=15).
- **Reason**: Native function calling provides high-reliability parameter extraction and tool invocation without brittle markdown scraping.
- **Status**: Accepted.

---

### ADR-005
- **Title**: Deterministic Rule-Based Fallback Agent
- **Decision**: Implement FallbackAgent behind the same ILLMAgent interface, using regex and keyword parsing. The fallback always outputs a Bar Chart.
- **Reason**: Mandated by specification. Guarantees 100% operational availability if LLM API keys are absent, quotas are exceeded, or network latency spikes.
- **Status**: Accepted.

---

### ADR-006
- **Title**: Canonical QueryPlan and QueryPlanValidator Layer
- **Decision**: Interpose an explicit, validated QueryPlan between agent decision-making and MCP tool invocation.
- **Reason**: Prevents hallucinated tools, illegal dates, out-of-range limits, and invalid parameters from reaching the analytical database layer.
- **Status**: Accepted.

---

### ADR-007
- **Title**: Global Canonical Revenue Invariant
- **Decision**: Across all tools and queries, revenue is defined strictly as $\sum (\text{order\_items.price})$ for orders where $\text{order\_status} = 'delivered'$. Freight is excluded unless explicitly requested.
- **Reason**: Prevents contradictory revenue figures between order trends, category performance, and seller rankings.
- **Status**: Accepted.

---

### ADR-008
- **Title**: Canonical Order Volume Definition
- **Decision**: Order volume is defined strictly as $\text{COUNT(DISTINCT orders.order\_id)}$ where $\text{order\_status} = 'delivered'$.
- **Reason**: Sales analytics must reflect fulfilled orders. Cancelled transactions do not represent completed economic activity.
- **Status**: Accepted.

---

### ADR-009
- **Title**: Analytical Grain Rules & Join Pre-Aggregation Invariant
- **Decision**: Multi-table queries across differing one-to-many grains (e.g. order_items vs order_reviews vs order_payments) must aggregate in CTEs or subqueries at their native grain prior to joining.
- **Reason**: Eliminates Cartesian row explosion and prevents join multiplication errors where metrics are artificially multiplied.
- **Status**: Accepted.

---

### ADR-010
- **Title**: Deterministic ResultComposer for Multi-Tool Queries
- **Decision**: Execute 4 explicit composition recipes (A through D) in memory within ResultComposer rather than delegating multi-tool join logic to the LLM.
- **Reason**: Guarantees deterministic, mathematically correct joins on shared keys (category, period, seller_id, state).
- **Status**: Accepted.

---

### ADR-011
- **Title**: Data-Driven Deterministic Chart Selection Precedence Tree
- **Decision**: Use ChartSelector with an 8-level precedence tree to choose the visualization based on data dimensions, measures, and cardinality.
- **Reason**: Guarantees strict compliance with the PDF chart mapping rules (line, dual-axis line, horizontal bar, vertical bar, donut, scatter, stacked horizontal bar).
- **Status**: Accepted.

---

### ADR-012
- **Title**: Mixed-Unit Categorical Charts Handled as Ambiguous (Primary + Alternative)
- **Decision**: Categorical comparisons with incompatible units (e.g. order volume [thousands] vs review rating [1-5]) are classified as ambiguous data shapes and yield a toggleable Primary and Alternative chart.
- **Reason**: Prevents distorted single-axis visuals where one metric is crushed to a flat line.
- **Status**: Accepted.

---

### ADR-013
- **Title**: Dashboard Persistence and Raw Snapshot Storage
- **Decision**: Pinned charts are saved in SQLite (pinned_charts.db) storing the raw underlying tabular data snapshot alongside the Chart.js visual configuration.
- **Reason**: Enables DiffEngine to re-run queries upon refresh and calculate numerical, distribution, and ranking deltas without parsing DOM configurations.
- **Status**: Accepted.

---

### ADR-014
- **Title**: Epsilon-Protected DiffEngine with Entity Tracking
- **Decision**: Detect significant changes using relative delta $\\Delta_{rel}$ with threshold $\\epsilon = 1e-4$, flagging changes $\\ge 5\\%$, top-rank leader flips, Jaccard similarity $< 0.8$, share shifts $\\ge 5\\%$, and tracking dded/
emoved entities.
- **Reason**: Prevents division-by-zero errors on zero bases and provides human-readable explanations of data shifts.
- **Status**: Accepted.

---

### ADR-015
- **Title**: Dual-Mirror Dataset Bootstrap Protocol
- **Decision**: Check local ./data/*.csv first, then fetch from a pinned public repository/mirror with SHA-256 validation and row count assertions.
- **Reason**: Guarantees docker compose up starts with zero manual configuration and avoids requiring Kaggle CLI credentials.
- **Status**: Accepted.

---

### ADR-016
- **Title**: Independent Reference SQL Verification Suite
- **Decision**: Acceptance tests compare MCP tool outputs against independent, handwritten reference SQL queries.
- **Reason**: Proves analytical accuracy and verifies that no join multiplication or row leakage occurs.
- **Status**: Accepted.
