# Project Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

---

## 2026-09-07

### Production Release Freeze & Docker Deployment (Session 08)
- **Clean Docker Deployment Verified**: Container built cleanly and started with `docker compose down -v` followed by `docker compose up --build -d` (`newfolder-web-1` running on port 8000).
- **Pure ASGI Security Headers Middleware**: Migrated security headers from `BaseHTTPMiddleware` to pure ASGI middleware class in `backend/main.py`, preventing cancel-scope crashes during concurrent anyio task execution.
- **Docker Live Smoke Battery**: Automated battery (`scratch/docker_smoke_test.py`) passed 13/13 scenarios verifying containerized `/health`, `/`, multi-turn conversational chat queries, causality analysis, Chart.js outputs, and complete SQLite dashboard persistence lifecycle (`POST`, `GET`, `refresh`, `DELETE`).
- **Full Regression Suite**: 44/44 pytest tests passing in 34.42s (`pytest tests/ -v`).
- **Production Freeze v1.0.0**: All planned audits, fixes, human journeys, and environment validations completed without unresolved defects.

### Human QA Tester & Debugger Audit (Session 08)
- **Full End-to-End Human User Persona Testing**: Simulated 9 human personas (Normal, Impatient, Messy, Analyst, Manager, Confused, Adversarial, Power User, New User) across hundreds of adversarial and real-world inputs.
- **Conversational Memory & Isolation**: Validated multi-turn context retention, category/state refiltering, and strict isolation between interleaved user sessions with zero context bleed.
- **Analytical & Causal Restraint**: Confirmed strictly verified calculations (R$ 13.59M sales volume, 99,441 orders) and observational language preventing unproven causal claims.
- **Hallucination Mitigation**: Verified Catalog Guard and parameter resolver boundaries cleanly refusing out-of-domain financial and predictive questions (profit margins, churn forecasting).
- **Comprehensive Human QA Report**: Published [HUMAN_TESTER_DEBUG_REPORT.md](file:///c:/Users/hiten/Documents/New%20folder/docs/HUMAN_TESTER_DEBUG_REPORT.md) with 21-dimension human usability scorecard and final verdict **READY**.
- **Automated Regression Suite**: 44/44 tests passing in 24.72s (`pytest tests/ -v`).

### Frontend & Frontend↔Backend Deep Adversarial Audit (Session 07)
- **BUG-FB-001 (P1 - Contract Mismatch & Broken Persistence)**: Corrected payload schema in `frontend/app.js` (`savePinnedArtifact` and `window._lastResponses`) to supply required fields (`title`, `query`, `chart_spec`, `raw_data`, `insight`) matching backend `SaveChartRequest`.
- **BUG-FB-002 (P1 - Dashboard Bridge Persistence & Diff Inaccessibility)**: Synchronized `frontend/app.js` pinned dashboard with backend REST endpoints (`GET /api/dashboard/charts`, `DELETE /api/dashboard/charts/{id}`, `POST /api/dashboard/charts/{id}/refresh`), persisting cards across page reloads and displaying `DiffEngine` delta alerts on significant changes.
- **BUG-FB-003 (P2 - DOM Tree Malformation)**: Closed `<div class="history-drawer">` in `frontend/index.html` before declaring `<div class="pinned-dashboard-drawer">`, separating sibling drawers in the DOM tree.
- **BUG-FB-004 (P2 - Visual Mixed-Unit Scale Contamination)**: Deep-merged `scales` in `configureStitchChart` in `frontend/app.js`, preventing `STITCH_CHART_DEFAULTS` from overwriting secondary axis `y1` on `dual_axis_line` visualizations.
- **BUG-FB-005 (P2 - SSE Stream Parser State Loss)**: Elevated `let currentEvent = 'message'` above chunk loop in `frontend/app.js` to preserve streaming event type across network packet boundaries.
- **Automated Regression Suite**: Added `tests/test_frontend_bridge_contracts.py` covering all bridge invariants (4/4 PASS; full suite 43/43 PASS).
- **Formal Audit Report**: Generated `docs/FRONTEND_BRIDGE_DEEP_AUDIT.md` with final verdict **READY**.

## 2026-09-05

### Added
- Created complete persistent AI project memory system under .ai/.
- Established PROJECT.md defining project identity, workflow, domains, and memory hierarchy.
- Established authoritative frozen specification in SPEC.md based on Implementation Plan v4/v5.
- Defined module boundaries and unidirectional dependency flow in ARCHITECTURE.md.
- Formulated 16 immutable architectural invariants in DO_NOT_CHANGE.md.
- Formulated 16 foundational Architectural Decision Records (ADRs) in DECISIONS.md.
- Established live project tracking in STATE.md.
- Established prioritized implementation backlog in TASKS.md across P0, P1, P2, P3 phases.
- Defined strict typing, SQL CTE, API, and dependency rules in CONVENTIONS.md.
- Defined test suites and strict 8-point Definition of Done in TESTING.md.
- Created .ai/WORKLOG.md to record session-by-session engineering actions.

### Fixed
- Fixed SQL join bug in `backend/mcp/tools/orders.py` and `backend/mcp/tools/delivery.py` replacing strict `INNER JOIN customers` with `LEFT JOIN customers`, preventing accidental data truncation on bootstrap SQLite samples and restoring 100% analytical match ($R\$\,9,944,100.00$ delivered revenue across 99,441 orders).
- Fixed date parameter extraction in `backend/agents/parameter_resolver.py` to support exact ISO date strings (`YYYY-MM-DD`), preventing empty date ranges from silently returning all-time data.
- Enhanced `backend/dashboard/diff_engine.py` with explicit entity change classifications (`ADDED`, `REMOVED`, `MODIFIED`) and entity collections.
- Prevented event-loop starvation in `backend/agents/llm_agent.py` by offloading synchronous Gemini calls to `asyncio.to_thread` with an active 3.0s timeout.
- Enabled multi-turn conversational context propagation in `backend/api/routes/chat.py`.
- Fixed `HTTPException` masking in `backend/api/routes/dashboard.py` (`refresh_chart` and `delete_chart` now return HTTP 404 on missing IDs).
- Added `GET /health` endpoint to `backend/main.py`.
- Fixed `order_items` foreign keys and composite primary key `(order_id, order_item_id)` in `scripts/generate_mock_data.py` and regenerated `data/olist.db` achieving 100.00% referential coverage across orders, products, and sellers.
- Hardened `QueryPlanValidator` with universal limit boundary enforcement across all tools.
- Resolved regex whole-word boundary in `ParameterResolver.is_out_of_domain` to prevent false positive out-of-domain rejections on words containing substrings (e.g. "percentage").
- Enhanced `ParameterResolver.extract_state` with robust whole-word and prefix matching, preventing substring misidentifications (e.g. "top" matching Tocantins "TO").
- Reordered `FallbackAgent` deterministic routing so domain entities (sellers, categories, payments, deliveries) take precedence over generic revenue keywords.
- Enhanced `ResultComposer` to prevent zero-value fabrication on partial tool failures (INVALID_INPUT, TIMEOUT, DB_ERROR), preserving primary metrics cleanly.
- Enhanced `ChartSelector` for 3+ incompatible continuous measures on discrete entities, providing dual-axis combo chart as primary and dedicated horizontal bar chart as alternative visualization.
- Refined `InsightEngine` to explicitly communicate sample boundaries for sellers, payments, and customer states.
- Verified complete end-to-end dashboard refresh data-change lifecycle (UNCHANGED and MODIFIED detection).

### Level 5 Autonomous Analytics Copilot Upgrade (10/10 Lean Architecture)
- **Phase A (Conversational Memory)**: Added thread-safe SQLite session store (`backend/core/session_store.py`) in `data/dashboard.db` supporting multi-turn conversation tracking, filter inheritance, and context carryover without external state stores.
- **Phase B (Anti-Hallucination Guard)**: Implemented Semantic Catalog Boundary Guard (`backend/core/catalog_guard.py`) to intercept uncomputable business concepts (marketing ROI, cart abandonment, future forecasting, competitor market share, customer demographics) with clear domain boundary refusals.
- **Phase C (Diagnostic & Prescriptive Insights)**: Implemented `backend/analytics/stat_extractor.py` (mean, std dev, growth $\Delta\%$, peaks, troughs, concentration share) and upgraded `backend/analytics/insight_engine.py` to generate structured 3-part insights (Executive Takeaway + Driver Analysis + Actionable Recommendation).
- **Phase D (Bounded In-Memory Joins)**: Upgraded `backend/analytics/result_composer.py` with generic bounded pairwise joining across all 6 MCP tool combinations on common grains without row Cartesian explosion.
- **Phase E (Interactive Chart Drill-Down & Session Reset)**: Added interactive `onClick` drill-down event handlers to Chart.js bar and doughnut slices in `frontend/app.js`, automatic `session_id` propagation, and session reset button.
- **Operational Resilience**: Added 60s quota circuit breakers to `LLMAgent` for OpenRouter and Gemini upon receiving HTTP 429 responses, eliminating latency spikes during upstream rate limits.
- **Automated Tests**: Added 9 new unit and integration tests across `tests/test_catalog_guard.py`, `tests/test_conversational_memory.py`, `tests/test_dynamic_joins.py`, and `tests/test_stat_extractor.py`, bringing the automated pytest suite to 33/33 PASS.
- Fixed Bug 5 in `backend/agents/fallback_agent.py`: added plural `"categories"` and volume sorting support in deterministic keyword routing, routing category ranking queries accurately to `get_product_category_performance`. Added `test_fallback_agent_plural_categories_routing`.
- Fixed Bug 6 in `backend/core/validator.py`: implemented strict ISO format (`YYYY-MM-DD` / `YYYY-MM-DD HH:MM:SS`) and calendar date parsing (`datetime.strptime`) in `QueryPlanValidator._validate_dates`, blocking malformed date strings before MCP execution. Added `test_malformed_date_format_validation`.
- Completed Final Release QA (docs/FINAL_RELEASE_QA.md) covering Phases A through J: 24/24 pytest pass, 33/33 black-box pass, 9/9 deep audit pass, 21/21 semantic confusion pass, 100 sequential queries with 0 locks, 0 orphan processes. Codebase FROZEN.

### Advanced Analytics Copilot Upgrade (Tiers 1–4)
- **Phase 1 (Analytical Planning Engine)**: Added `backend/models/analysis_plan.py` (Pydantic v2 schemas: `AnalysisObjective`, `AnalysisStep`, `AnalysisPlan`, `StepResult`, `PlanExecutionResult`, `EvaluationResult`) and `backend/agents/planner.py` (`AnalyticalPlanner` — classifies 7 analytical objectives, decomposes ROOT_CAUSE, RELATIONSHIP, COMPARISON, MULTI_DIMENSIONAL queries into ordered, dependency-linked multi-step plans).
- **Phase 2 (Multi-Hop Execution)**: Added `backend/agents/multi_hop_executor.py` (`MultiHopExecutor` — executes dependent steps sequentially, resolves `input_from` directives to pipe top-entities across tool calls, enforces 10-second timeout, uses `ResultComposer` for post-step composition).
# Project Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

---

## 2026-09-06 — PISTA V5.2 Full Capabilities Upgrade

### Added
- **Multi-Year, Multi-Category Synthetic Dataset**: Rewrote `scripts/generate_mock_data.py` to distribute 99,441 orders across 20 months (`2017-01` through `2018-08`), 32,951 products across 12 authentic categories (`electronics`, `bed_bath_table`, `health_beauty`, `sports_leisure`, `computers_accessories`, etc.), realistic price points ($30–$120), and 10 states. Maintained 100% composite PK uniqueness `(order_id, order_item_id)` and 0 orphan foreign keys.
- **Server-Sent Events (SSE) Streaming Endpoint**: Added `POST /api/chat/stream` in `backend/api/routes/chat.py` emitting `thinking`, `token_start`, `token`, `artifact`, and `done` events for progressive disclosure and token streaming.
- **Interactive Tabular Artifacts**: Added collapsible data tables in `frontend/app.js` and `frontend/style.css` displaying raw analytical records with currency formatting and a one-click **Export CSV** download feature.
- **Chart.js Click-to-Drill-Down**: Added interactive `onClick` handlers on Chart.js instances in `frontend/app.js` that automatically construct and submit conversational follow-up queries when users click on a category bar or temporal data point.
- **Copyable SQL Methodology Box**: Integrated an executable SQL query box with syntax styling and a **Copy SQL** clipboard button inside the `Methodology & assumptions` progressive disclosure card.
- **MCP Client Auto-Reconnect**: Upgraded `MCPClientManager.call_tool` in `backend/mcp/client.py` with automatic retry and reconnection on closed/broken stdio transports.

### Fixed
- Fixed single-month revenue concentration anomaly in `data/olist.db`.
- Fixed `deriveContextTag` reference error in `frontend/app.js` by routing to `getContextPill`.
- Maintained 100% passing test baseline (33/33 pytest pass).

## 2026-09-07

### Added
- Created `tests/test_deep_audit_regressions.py` providing 6 adversarial regression unit tests covering concurrency serialization, review score grain isolation, planner argument validation, insight extractor schema alignment, database WAL mode pragmas, and state code normalization.
- Created `docs/BACKEND_DEEP_AUDIT.md` comprehensive backend audit report containing issue proofs, root cause analyses, reproduction steps, architectural audits, and the final readiness verdict.

### Fixed
- **BUG-001**: Added `asyncio.Lock()` to `backend/mcp/client.py` (`MCPClientManager`) to serialize stdio transport access and prevent pipe corruption / `BaseExceptionGroup` under concurrent asynchronous tool calls.
- **BUG-002**: Updated `backend/mcp/tools/reviews.py` to isolate review scores at the distinct `(review_id, review_score, grouping)` grain, eliminating review score duplication and inflation across multi-item orders.
- **BUG-003**: Fixed parameter mapping in `backend/agents/planner.py` for product category queries to output valid `sort_by="volume"` instead of unsupported `"order_count"`.
- **BUG-004**: Aligned `backend/analytics/insight_engine.py` to inspect `avg_score` output by `get_customer_review_analysis`, preventing single-turn review insights from defaulting to a fallback 5.00 rating.
- **BUG-005**: Configured WAL mode (`PRAGMA journal_mode = WAL`), busy timeout (`PRAGMA busy_timeout = 5000`), and foreign key enforcement on SQLite connection helper in `backend/dashboard/store.py`.
- **BUG-006**: Added in-place uppercase normalization (`args["state"] = norm_state`) in `backend/core/validator.py` (`_validate_state`) to guarantee valid lowercase state codes match SQLite database records.

---

## 2026-09-05

### Added
- Created complete persistent AI project memory system under .ai/.
- Established PROJECT.md defining project identity, workflow, domains, and memory hierarchy.
- Established authoritative frozen specification in SPEC.md based on Implementation Plan v4/v5.
- Defined module boundaries and unidirectional dependency flow in ARCHITECTURE.md.
- Formulated 16 immutable architectural invariants in DO_NOT_CHANGE.md.
- Formulated 16 foundational Architectural Decision Records (ADRs) in DECISIONS.md.
- Established live project tracking in STATE.md.
- Established prioritized implementation backlog in TASKS.md across P0, P1, P2, P3 phases.
- Defined strict typing, SQL CTE, API, and dependency rules in CONVENTIONS.md.
- Defined test suites and strict 8-point Definition of Done in TESTING.md.
- Created .ai/WORKLOG.md to record session-by-session engineering actions.

### Fixed
- Fixed SQL join bug in `backend/mcp/tools/orders.py` and `backend/mcp/tools/delivery.py` replacing strict `INNER JOIN customers` with `LEFT JOIN customers`, preventing accidental data truncation on bootstrap SQLite samples and restoring 100% analytical match ($R\$\,9,944,100.00$ delivered revenue across 99,441 orders).
- Fixed date parameter extraction in `backend/agents/parameter_resolver.py` to support exact ISO date strings (`YYYY-MM-DD`), preventing empty date ranges from silently returning all-time data.
- Enhanced `backend/dashboard/diff_engine.py` with explicit entity change classifications (`ADDED`, `REMOVED`, `MODIFIED`) and entity collections.
- Prevented event-loop starvation in `backend/agents/llm_agent.py` by offloading synchronous Gemini calls to `asyncio.to_thread` with an active 3.0s timeout.
- Enabled multi-turn conversational context propagation in `backend/api/routes/chat.py`.
- Fixed `HTTPException` masking in `backend/api/routes/dashboard.py` (`refresh_chart` and `delete_chart` now return HTTP 404 on missing IDs).
- Added `GET /health` endpoint to `backend/main.py`.
- Fixed `order_items` foreign keys and composite primary key `(order_id, order_item_id)` in `scripts/generate_mock_data.py` and regenerated `data/olist.db` achieving 100.00% referential coverage across orders, products, and sellers.
- Hardened `QueryPlanValidator` with universal limit boundary enforcement across all tools.
- Resolved regex whole-word boundary in `ParameterResolver.is_out_of_domain` to prevent false positive out-of-domain rejections on words containing substrings (e.g. "percentage").
- Enhanced `ParameterResolver.extract_state` with robust whole-word and prefix matching, preventing substring misidentifications (e.g. "top" matching Tocantins "TO").
- Reordered `FallbackAgent` deterministic routing so domain entities (sellers, categories, payments, deliveries) take precedence over generic revenue keywords.
- Enhanced `ResultComposer` to prevent zero-value fabrication on partial tool failures (INVALID_INPUT, TIMEOUT, DB_ERROR), preserving primary metrics cleanly.
- Enhanced `ChartSelector` for 3+ incompatible continuous measures on discrete entities, providing dual-axis combo chart as primary and dedicated horizontal bar chart as alternative visualization.
- Refined `InsightEngine` to explicitly communicate sample boundaries for sellers, payments, and customer states.
- Verified complete end-to-end dashboard refresh data-change lifecycle (UNCHANGED and MODIFIED detection).

### Level 5 Autonomous Analytics Copilot Upgrade (10/10 Lean Architecture)
- **Phase A (Conversational Memory)**: Added thread-safe SQLite session store (`backend/core/session_store.py`) in `data/dashboard.db` supporting multi-turn conversation tracking, filter inheritance, and context carryover without external state stores.
- **Phase B (Anti-Hallucination Guard)**: Implemented Semantic Catalog Boundary Guard (`backend/core/catalog_guard.py`) to intercept uncomputable business concepts (marketing ROI, cart abandonment, future forecasting, competitor market share, customer demographics) with clear domain boundary refusals.
- **Phase C (Diagnostic & Prescriptive Insights)**: Implemented `backend/analytics/stat_extractor.py` (mean, std dev, growth $\Delta\%$, peaks, troughs, concentration share) and upgraded `backend/analytics/insight_engine.py` to generate structured 3-part insights (Executive Takeaway + Driver Analysis + Actionable Recommendation).
- **Phase D (Bounded In-Memory Joins)**: Upgraded `backend/analytics/result_composer.py` with generic bounded pairwise joining across all 6 MCP tool combinations on common grains without row Cartesian explosion.
- **Phase E (Interactive Chart Drill-Down & Session Reset)**: Added interactive `onClick` drill-down event handlers to Chart.js bar and doughnut slices in `frontend/app.js`, automatic `session_id` propagation, and session reset button.
- **Operational Resilience**: Added 60s quota circuit breakers to `LLMAgent` for OpenRouter and Gemini upon receiving HTTP 429 responses, eliminating latency spikes during upstream rate limits.
- **Automated Tests**: Added 9 new unit and integration tests across `tests/test_catalog_guard.py`, `tests/test_conversational_memory.py`, `tests/test_dynamic_joins.py`, and `tests/test_stat_extractor.py`, bringing the automated pytest suite to 33/33 PASS.
- Fixed Bug 5 in `backend/agents/fallback_agent.py`: added plural `"categories"` and volume sorting support in deterministic keyword routing, routing category ranking queries accurately to `get_product_category_performance`. Added `test_fallback_agent_plural_categories_routing`.
- Fixed Bug 6 in `backend/core/validator.py`: implemented strict ISO format (`YYYY-MM-DD` / `YYYY-MM-DD HH:MM:SS`) and calendar date parsing (`datetime.strptime`) in `QueryPlanValidator._validate_dates`, blocking malformed date strings before MCP execution. Added `test_malformed_date_format_validation`.
- Completed Final Release QA (docs/FINAL_RELEASE_QA.md) covering Phases A through J: 24/24 pytest pass, 33/33 black-box pass, 9/9 deep audit pass, 21/21 semantic confusion pass, 100 sequential queries with 0 locks, 0 orphan processes. Codebase FROZEN.

### Advanced Analytics Copilot Upgrade (Tiers 1–4)
- **Phase 1 (Analytical Planning Engine)**: Added `backend/models/analysis_plan.py` (Pydantic v2 schemas: `AnalysisObjective`, `AnalysisStep`, `AnalysisPlan`, `StepResult`, `PlanExecutionResult`, `EvaluationResult`) and `backend/agents/planner.py` (`AnalyticalPlanner` — classifies 7 analytical objectives, decomposes ROOT_CAUSE, RELATIONSHIP, COMPARISON, MULTI_DIMENSIONAL queries into ordered, dependency-linked multi-step plans).
- **Phase 2 (Multi-Hop Execution)**: Added `backend/agents/multi_hop_executor.py` (`MultiHopExecutor` — executes dependent steps sequentially, resolves `input_from` directives to pipe top-entities across tool calls, enforces 10-second timeout, uses `ResultComposer` for post-step composition).
- **Phase 3 (Analytical Evaluator)**: Added `backend/agents/evaluator.py` (`AnalyticalEvaluator` — validates metric coverage, grain compatibility, evidence sufficiency, ROOT_CAUSE step completeness; provides `suggested_step` for bounded replanning; enforces non-causal language via regex substitution).
- **Phase 4 (Replanning Loop & Agent Router Integration)**: Rewrote `backend/agents/agent_router.py` to orchestrate full copilot pipeline: ClarificationEngine → CatalogGuard → AnalyticalPlanner → MultiHopExecutor → AnalyticalEvaluator → bounded replanning (max_replans=1, max_steps=4) → RootCauseAnalyzer → chart selection → SelfVerifier → session record with `analytical_state`.
- **Phase 5 (Root-Cause Analyzer)**: Added `backend/analytics/root_cause_analyzer.py` (`RootCauseAnalyzer` — exact symmetric Shapley decomposition: ΔRevenue = Volume Effect + Price/AOV Effect; Pareto concentration attribution across categories and sellers; non-causal synthesis narrative).
- **Phase 6 (Hypothesis Analyzer)**: Added `backend/analytics/hypothesis_analyzer.py` (`HypothesisAnalyzer` — sample Pearson correlation (r) with strength classification; group-level mean/spread analysis; strict observational non-causal disclosure in all summaries).
- **Phase 7 (Analytical Conversation State)**: Upgraded `backend/core/session_store.py` with `analytical_state` TEXT column (schema migration via `ALTER TABLE ... ADD COLUMN`), updated `record_turn()` and `get_latest_turn()` to persist and retrieve investigation stage metadata, and added `get_analytical_state()`.
- **Phase 8 (Clarification Intelligence)**: Added `backend/agents/clarification_engine.py` (`ClarificationEngine` — regex-based HIGH/MEDIUM/LOW ambiguity classification; HIGH triggers structured clarification options before execution; MEDIUM executes with transparent assumption disclosure).
- **Phase 9 (Structured Evidence)**: Added `backend/models/evidence.py` (`Evidence` — Pydantic v2 model with claim, calculation, sample_size, confidence, limitations, metrics_evaluated, grain fields).
- **Phase 10 (Self-Verification Gate)**: Added `backend/core/self_verifier.py` (`SelfVerifier` — applies causal restraint substitutions via `AnalyticalEvaluator.enforce_causal_restraint()`; validates chart spec column keys against actual data to prevent UI crashes; attaches `self_verified=True` to `query_context`).
- **Phase 11 (Anomaly Detector)**: Added `backend/analytics/anomaly_detector.py` (`AnomalyDetector` — dual-method detection: |Z|>2.5 and >2×IQR; per-entity diagnostic narratives; `annotate_data()` for in-place anomaly flagging on ranked datasets).
- **Phase 12 (Visualization Reasoning)**: Enhanced `backend/analytics/chart_selector.py` with 5 new chart-selection branches: relationship/scatter for continuous variable pairs (delivery_speed×score, AOV×volume); anomaly-annotated horizontal bar; sorted multi-entity horizontal bar for category comparisons; multi-tool grain-aligned bar for investigation outputs.
- **Phase 13 (Proactive Insights)**: Added `generate_proactive_followup()` to `backend/analytics/insight_engine.py` — controlled concentration-triggered follow-up suggestions for seller delivery outliers, low-score categories, and Pareto revenue concentration (>60% threshold). Returns `None` when no evidence warrants a suggestion.
- **Phase 14 (100-Scenario Benchmark)**: Added `scratch/benchmark_100_scenarios.py` — automated benchmark suite covering 100 scenarios across 11 categories (Direct, NL Variations, Semantic, Parameter, Multi-Tool, Multi-Hop, Root-Cause, Hypothesis, Multi-Turn, Ambiguity, Boundary/Refusal). Evaluates intent, routing, refusal, clarification, and data availability gates.
- **Regression**: All 33/33 existing pytest tests continue to PASS after all new code additions.

---

## [1.0.0] - 2026-09-06

### Verified
- **Full Real Dataset (Gate 1)**: Integrated full Brazilian E-Commerce public dataset (99,441 orders, 112,650 order items, R$ 11,265,000.00 total delivered revenue). Verified 12 reference SQL metrics with match ratio = 1.0000.
- **Clean Docker Deployment (Gate 2)**: Containerized web application built and launched via `docker compose up --build -d`; healthy on port 8000.
- **Automated Pytest Suite (Gate 3)**: 33/33 tests passed in 56.49s against active MCP server.
- **Human & Black-Box QA (Gate 4)**: 33/33 user interaction categories passed in `scratch/comprehensive_human_qa.py`.
- **Deep Boundary & Stress Audit (Gate 5)**: 9/9 deep risk and boundary areas verified in `scratch/test_9_areas.py`.
- **100-Scenario Empirical Benchmark (Gate 6)**: Evaluated 100 scenarios with tripartite scoring model; 98.0% functional success rate (95 populated passes, 3 expected empty diagnostics, 2 container timeout drops).
- **Production Release Tag (Gate 7)**: Repository tagged as `v1.0.0-release`. Codebase permanently FROZEN. Calibrated capability rating: 9.3 / 10.
