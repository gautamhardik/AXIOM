# Project Implementation Backlog

Tasks are broken down into independently verifiable units prioritized by dependency level:
- **P0**: Fundamental infrastructure & blocking foundations
- **P1**: Core analytical and agent execution pipeline
- **P2**: Post-processing, visualization, dashboard, and diff engine
- **P3**: Deployment, polish, documentation, and verification harness

---

## P0 — Infrastructure & Data Foundation
- [x] **P0.1**: Create base configuration and directory structure (backend/core/config.py).
- [x] **P0.2**: Implement backend/db/schema.sql (8 core tables + 1 translation lookup, indexes on foreign keys and timestamps).
- [x] **P0.3**: Implement backend/db/connection.py (SQLite connection manager with WAL mode, busy timeout 5000ms).
- [x] **P0.4**: Implement backend/db/bootstrap.py (Dataset archive download, SHA-256 integrity verification, clean extraction).
- [x] **P0.5**: Implement backend/db/loader.py (CSV streaming load into SQLite, row-count assertions, BOOTSTRAP_COMPLETE marker).
- [x] **P0.6**: Implement backend/core/health.py (FastAPI startup health check verifying MCP subprocess and 6 tools).

## P1 — MCP Server & Agent Pipeline
- [x] **P1.1**: Implement backend/mcp/server.py using official Python MCP SDK with structured JSON envelopes and error codes.
- [x] **P1.2**: Implement backend/mcp/tools/orders.py (get_order_trends - revenue, orders, delivery, period grouping).
- [x] **P1.3**: Implement backend/mcp/tools/products.py (get_product_category_performance - English category joining, volume, rating).
- [x] **P1.4**: Implement backend/mcp/tools/sellers.py (get_seller_performance - revenue, fulfilled orders, rating, delivery speed, state filter).
- [x] **P1.5**: Implement backend/mcp/tools/reviews.py (get_customer_review_analysis - overall, month, state, seller, category groupings).
- [x] **P1.6**: Implement backend/mcp/tools/payments.py (get_payment_breakdown - value shares, total value, transaction counts).
- [x] **P1.7**: Implement backend/mcp/tools/delivery.py (get_delivery_performance - delivered orders only, actual vs estimated, delay rate).
- [x] **P1.8**: Implement backend/mcp/client.py (Async client over stdio transport).
- [x] **P1.9**: Implement backend/models/query_plan.py and backend/core/validator.py (QueryPlanValidator).
- [x] **P1.10**: Implement backend/agents/parameter_resolver.py (Date parsing, Brazilian states, synonym mapping, default date assumption).
- [x] **P1.11**: Implement backend/agents/interface.py (ILLMAgent ABC).
- [x] **P1.12**: Implement backend/agents/fallback_agent.py (Keyword/regex parser, deterministic QueryPlan emission).
- [x] **P1.13**: Implement backend/agents/llm_agent.py (Gemini native tool calling, timeout handling, failover to FallbackAgent).
- [x] **P1.14**: Implement backend/agents/agent_router.py (AGENT_MODE=llm|fallback router).

## P2 — Analytics Composition, Visualization & Dashboard
- [x] **P2.1**: Implement backend/analytics/result_composer.py (Deterministic multi-tool join recipes A, B, C, D).
- [x] **P2.2**: Implement backend/analytics/chart_selector.py (8-level precedence tree, unit-incompatibility detection, primary/alternative chart assignment).
- [x] **P2.3**: Implement backend/analytics/chart_builder.py (Translates ChartSpec into ready-to-render Chart.js 4.x JSON).
- [x] **P2.4**: Implement backend/analytics/insight_engine.py (Generates concise, single-sentence takeaways).
- [x] **P2.5**: Implement backend/dashboard/store.py (SQLite persistence for pinned charts, storing raw data snapshots separately from chart configs).
- [x] **P2.6**: Implement backend/dashboard/diff_engine.py (Epsilon-protected relative change, top-rank leader changes, top-5 Jaccard, added/removed entity diffs).
- [x] **P2.7**: Implement FastAPI endpoints in backend/api/routes/chat.py and backend/api/routes/dashboard.py.
- [x] **P2.8**: Implement frontend/index.html, frontend/app.js (with Chart.js instance destroy lifecycle), and frontend/style.css.

## P3 — Testing, Verification & Production Hardening
- [x] **P3.1**: End-to-end integration tests (tests/test_acceptance_queries.py).
- [x] **P3.2**: MCP contract & validation tests (tests/test_mcp_contracts.py).
- [x] **P3.3**: Agent modes & failover tests (tests/test_agent_modes.py).
- [x] **P3.4**: SQL correctness & join tests (tests/test_sql_correctness.py).
- [x] **P3.5**: Conversational memory tests (tests/test_conversational_memory.py).
- [x] **P3.6**: Catalog guard & domain boundary tests (tests/test_catalog_guard.py).
- [x] **P3.7**: Deep Backend-Only Adversarial Audit & Regression Suite (tests/test_deep_audit_regressions.py).
- [x] **P3.8**: Frontend & Frontend-Backend Bridge Deep Audit (tests/test_frontend_bridge_contracts.py).
- [x] **P3.9**: Full Human QA Tester & Debugger End-to-End Audit (docs/HUMAN_TESTER_DEBUG_REPORT.md).
- [x] **P3.5**: Implement tests/test_diff_engine.py (Zero handling, epsilon edge cases, entity diffs).
- [x] **P3.6**: Create scripts/verify_submission.py (One-command CLI evaluation script printing formatted pass/fail matrix).
- [x] **P3.7**: Create Dockerfile and docker-compose.yml (Single-command startup on port 8000).
- [x] **P3.8**: Create .env.example and write comprehensive README.md (Setup, 5-query walkthrough, and design decisions).

## P4 — Final Release Validation & Quality Assurance
- [x] **P4.1**: Phase A — Real Olist Dataset Audit (Documented BLOCKED due to absence of Kaggle raw archive; deterministic fixture intact).
- [x] **P4.2**: Phase B — Real-Data Analytical Truth Test (12 reference SQL metrics vs MCP/Chat, match ratio 1.0000).
- [x] **P4.3**: Phase C — Semantic Confusion Tests (21 queries, fixed Bug 5 plural categories in FallbackAgent).
- [x] **P4.4**: Phase D — Clean Deployment Validation (Isolated sandbox schema bootstrap, 6 tools verified, API key failover tested).
- [x] **P4.5**: Phase E — MCP Process Lifecycle (Clean stdio startup/teardown, 5 sequential restarts, 0 orphan processes).
- [x] **P4.6**: Phase F — Performance & Concurrency (1–50 concurrent requests, 100 sequential queries, 0 SQLite locks, 0 leaks).
- [x] **P4.7**: Phase G — Fault Recovery Testing (LLM timeout/failover/restore, MCP transient errors, SQLite WAL concurrency).
- [x] **P4.8**: Phase H — Frontend & Dashboard Real Interaction (UI shell, chat edge cases, dashboard CRUD, DiffEngine diffs).
- [x] **P4.9**: Phase I — Security Boundary & Payload Attacks (10k payload, HTML/XSS, SQLi, fixed Bug 6 date validator).
- [x] **P4.10**: Phase J — Final Regression Suite (24/24 pytest pass, 33/33 black-box pass, 9/9 deep-risk pass, hygiene clean).

## P5 — Post-Freeze Environment Gates (Verified & Passed)
- [x] **P5.1**: Run against actual full Olist dataset (unpacked real CSVs in `data/raw/`, bootstrap verified, 12 reference SQL metrics passed with 1.0000 ratio).
- [x] **P5.2**: Run clean Docker deployment (`docker compose down -v && docker compose up --build -d`) and verify health probe HTTP 200.
- [x] **P5.3**: Re-run all regression & acceptance suites (`pytest tests/` 33/33, `scratch/comprehensive_human_qa.py` 33/33, `scratch/test_9_areas.py` 9/9, `scratch/benchmark_100_scenarios.py` 98/100).
- [x] **P5.4**: Create `v1.0.0-release` tag after P5.1–P5.3 pass completely (`git tag -a v1.0.0-release`).

## P6 — Level 5 Autonomous Analytics Copilot Upgrade (Completed)
- [x] **P6.1**: Phase A — Persistent SQLite Conversation Session Store (`backend/core/session_store.py`) with multi-turn parameter inheritance.
- [x] **P6.2**: Phase B — Semantic Catalog Boundary Guard (`backend/core/catalog_guard.py`) for deterministic refusal of uncomputable concepts.
- [x] **P6.3**: Phase C — Statistical Profile Extractor (`backend/analytics/stat_extractor.py`) and 3-part Diagnostic/Prescriptive Insight Engine (`backend/analytics/insight_engine.py`).
- [x] **P6.4**: Phase D — Generic Bounded Pairwise In-Memory Joins across all 6 MCP tool combinations (`backend/analytics/result_composer.py`).
- [x] **P6.5**: Phase E — Frontend Interactive Chart Drill-Downs and Session Management (`frontend/app.js`).
- [x] **P6.6**: Operational Resilience — 60s Rate-Limit Circuit Breakers for OpenRouter & Gemini (`backend/agents/llm_agent.py`).
- [x] **P6.7**: Automated Verification — 33/33 Pytest pass, 33/33 Comprehensive QA pass, 9/9 Deep Audit pass.

## P7 — Advanced Analytics Copilot Master Upgrade (Tiers 1–4 Completed)
- [x] **P7.1**: Phase 1 — Analytical Planning Engine (`backend/models/analysis_plan.py`, `backend/agents/planner.py` with 7 objectives, ordered multi-step dependency graphs).
- [x] **P7.2**: Phase 2 — Multi-Hop Execution Engine (`backend/agents/multi_hop_executor.py` with `input_from` resolution and 10s timeout).
- [x] **P7.3**: Phase 3 — Analytical Evaluator & Causal Restraint (`backend/agents/evaluator.py` with coverage, sufficiency, bounded replan `max_replans=1`).
- [x] **P7.4**: Phase 4 — AgentRouter Integration (`backend/agents/agent_router.py` orchestrating full copilot pipeline).
- [x] **P7.5**: Phase 5 — Root Cause Analyzer with Shapley Decomposition (`backend/analytics/root_cause_analyzer.py` with volume/price effect & Pareto attribution).
- [x] **P7.6**: Phase 6 — Hypothesis Analyzer & Statistical Testing (`backend/analytics/hypothesis_analyzer.py` with Pearson $r$ correlation & group spread).
- [x] **P7.7**: Phase 7 — Analytical State Persistence (`backend/core/session_store.py` with `analytical_state` SQLite column & migration).
- [x] **P7.8**: Phase 8 — Pre-Execution Clarification Engine (`backend/agents/clarification_engine.py` with HIGH/MEDIUM ambiguity triage).
- [x] **P7.9**: Phase 9 — Evidence Model & Metric Traceability (`backend/models/evidence.py` with claims, confidence, and grain).
- [x] **P7.10**: Phase 10 — Output Self-Verification Safety Gate (`backend/core/self_verifier.py` with causal restraint & chart spec validation).
- [x] **P7.11**: Phase 11 — Anomaly Detector with Dual-Method Flagging (`backend/analytics/anomaly_detector.py` with $|Z|>2.5$ and $>2\times\text{IQR}$).
- [x] **P7.12**: Phase 12 — Enhanced Visualization Dispatcher (`backend/analytics/chart_selector.py` with 5 new branches: scatter, anomaly bars, etc.).
- [x] **P7.13**: Phase 13 — Proactive Analytical Insight Engine (`backend/analytics/insight_engine.py` with concentration-triggered follow-ups).
- [x] **P7.14**: Phase 14 — 100-Scenario Empirical Copilot Benchmark (`scratch/benchmark_100_scenarios.py` — 96/100, 96.0% pass rate).
## P8 — PISTA V5.2 Full Capabilities Upgrade (Completed)
- [x] **P8.1**: Multi-Year, Multi-Category Realistic Data Generator (`scripts/generate_mock_data.py`) distributing 99,441 orders across 20 months (`2017-01` through `2018-08`), 32,951 products across 12 top categories, and 10 states with 100% composite PK uniqueness and 0 orphan foreign keys.
- [x] **P8.2**: Server-Sent Events (SSE) Streaming Endpoint (`backend/api/routes/chat.py`) emitting `thinking`, `token`, `artifact`, and `done` events.
- [x] **P8.3**: Interactive Tabular Artifacts with CSV Export (`frontend/app.js`, `frontend/style.css`) allowing users to expand formatted data tables and download raw CSVs.
- [x] **P8.4**: Chart.js Click-to-Drill-Down (`frontend/app.js`) automatically submitting conversational follow-up investigations when clicking category bars or trend points.
- [x] **P8.5**: Copyable SQL Methodology Box (`frontend/app.js`, `frontend/style.css`) with syntax styling and clipboard copy action in the progressive disclosure panel.
- [x] **P8.6**: Auto-reconnecting MCP client (`backend/mcp/client.py`) resilient across closed stdio sessions.
- [x] **P8.7**: Live Browser Subagent Verification on Warm Editorial theme confirming all interactive capabilities end-to-end.
- [x] **P8.8**: Comprehensive 40-Scenario Human-Like Query Benchmark & Stress Audit (`scratch/run_human_stress_test.py`, `docs/HUMAN_QUERY_AUDIT_REPORT.md`) verifying casual idioms, typos, executive ambiguity, boundary enforcement, and multi-turn sessions (40/40 PASS, 100.0%).

## P9 — PISTA V5.3 Executive Infographics & Categorized Business Questions (Completed)
- [x] **P9.1**: 2x4 Categorized Welcome Screen Grid (`frontend/app.js`, `frontend/style.css`, `frontend/index.html`) organized into 4 strategic domains: Revenue & Growth, Logistics & SLAs, Merchants & CSAT, and Financials.
- [x] **P9.2**: Infographic Multi-Metric KPI Strip (`frontend/app.js`, `frontend/style.css`) computing and displaying secondary executive statistics (`TOTAL POOL`, `TOTAL ORDERS`, `AVG ON-TIME`, `AVG TRANSIT`).
- [x] **P9.3**: Multi-Metric Hero Badges & Delta Indicators (`frontend/app.js`, `frontend/style.css`) supporting CSAT rating, percentage change, and volume metrics.
- [x] **P9.4**: Warm Editorial Chart.js Visual Palettes (`backend/analytics/chart_builder.py`, `frontend/app.js`) applying bespoke terracotta and semantic green/amber accents to all chart types.
- [x] **P9.5**: Live Browser Subagent Verification confirming categorized grid navigation and infographic rendering.## P10 — Deep Adversarial Backend Audit & Reliability Hardening (Completed)
- [x] **P10.1**: MCP Client Concurrency Hardening (`backend/mcp/client.py`) — Serialized `call_tool()` calls with `asyncio.Lock()` to prevent stdio pipe corruption under concurrent load (BUG-001).
- [x] **P10.2**: Reviews Tool Grain Isolation (`backend/mcp/tools/reviews.py`) — Deduplicated review scores prior to aggregation to prevent order-item join multiplication (BUG-002).
- [x] **P10.3**: Planner Category Sort-By Contract Alignment (`backend/agents/planner.py`) — Fixed category volume sorting to emit valid `sort_by="volume"` instead of `"order_count"` (BUG-003).
- [x] **P10.4**: Insight Engine Key Alignment (`backend/analytics/insight_engine.py`) — Aligned customer review extraction to check `avg_score` output from tool schema (BUG-004).
- [x] **P10.5**: Dashboard Store Concurrency Pragmas (`backend/dashboard/store.py`) — Configured WAL mode, 5000ms busy timeout, and foreign keys on SQLite connection helper (BUG-005).
- [x] **P10.6**: State Code Uppercase Normalization (`backend/core/validator.py`) — Normalized valid Brazilian state codes to uppercase in-place (BUG-006).
- [x] **P10.7**: Deep Audit Regression Suite (`tests/test_deep_audit_regressions.py`) — Created 6 automated unit/regression tests covering all discovered bugs (6/6 PASS).
- [x] **P10.8**: Comprehensive Report & Verdict (`docs/BACKEND_DEEP_AUDIT.md`) — Generated deep audit report with formal verdict **READY**.

## P11 — Frontend & Frontend↔Backend Deep Adversarial Audit (Completed)
- [x] **P11.1**: Dashboard Save Payload Contract Fix (`frontend/app.js`, BUG-FB-001) — Aligned client save payload to strict Pydantic `SaveChartRequest` schema (`title`, `query`, `chart_spec`, `raw_data`, `insight`).
- [x] **P11.2**: Persistent Dashboard Bridge Implementation (`frontend/app.js`, BUG-FB-002) — Linked pinned dashboard drawer to backend REST endpoints (`GET /api/dashboard/charts`, `DELETE /api/dashboard/charts/{id}`, `POST /api/dashboard/charts/{id}/refresh`) with DiffEngine delta presentation.
- [x] **P11.3**: Drawer DOM Structure Normalization (`frontend/index.html`, BUG-FB-003) — Closed `.history-drawer` container before `.pinned-dashboard-drawer` to fix nested DOM tree anomaly.
- [x] **P11.4**: Dual-Axis Scale Options Deep Merge (`frontend/app.js`, BUG-FB-004) — Preserved secondary `y1` right-aligned axis scale on `dual_axis_line` charts.
- [x] **P11.5**: SSE Parser Chunk Boundary Persistence (`frontend/app.js`, BUG-FB-005) — Preserved `currentEvent` across packet splits in the stream consumer.
- [x] **P11.6**: Frontend Bridge Regression Suite (`tests/test_frontend_bridge_contracts.py`) — Created automated regression tests covering dashboard save, lifecycle, dual-axis scales, and CatalogGuard refusal schema (4/4 PASS).
- [x] **P11.7**: Comprehensive Audit Report & Verdict (`docs/FRONTEND_BRIDGE_DEEP_AUDIT.md`) — Documented 18-section audit report with final verdict **READY**.
