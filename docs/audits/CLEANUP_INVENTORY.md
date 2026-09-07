# Repository Cleanup Inventory & Classification Matrix

**Date**: September 7, 2026  
**Auditor**: Antigravity AI Engineer & Repository Hygiene Auditor  
**Scope**: Full Repository (Root, backend/, frontend/, tests/, docs/, scripts/, scratch/, data/)  
**Baseline**: Commit `6c24ac6`, Tag `v1.0.0-release`, 44/44 Tests Passing

---

## 1. Classification Methodology
- **A. REQUIRED**: Core runtime architecture, models, API endpoints, frozen memory, Docker configurations, active regression tests.
- **B. OPTIONAL BUT INTENTIONAL**: Permanent regression/benchmark tools referenced by documentation or release gating.
- **C. TEMPORARY**: Ad-hoc one-off exploration/debugging scripts whose purpose is fully subsumed by permanent test suites.
- **D. GENERATED**: Runtime caches, compile artifacts, test execution dumps that must not be tracked in git.
- **E. DUPLICATE**: Redundant files matching canonical versions elsewhere in the tree.
- **F. DEAD**: Files or code paths confirmed completely unreferenced and unused.
- **G. OBSOLETE**: Pre-audit temporary investigation steps superseded by release test suites.

---

## 2. Complete File Inventory & Review Matrix

| File / Path | Classification | Evidence / References | Action Planned |
|---|---|---|---|
| `.ai/*` (PROJECT, SPEC, ARCHITECTURE, DO_NOT_CHANGE, DECISIONS, TASKS, CONVENTIONS, TESTING, STATE, CHANGELOG, WORKLOG, BASELINE, CAPABILITY_TARGETS, AGENTS) | **REQUIRED** | Core project memory hierarchy defined by user protocol | **KEEP** |
| `AGENTS.md` (root) | **DUPLICATE** | Exact byte-for-byte duplicate of `.ai/AGENTS.md` | **SAFE TO DELETE** |
| `Data Science Internship Assignment .pdf` | **OPTIONAL BUT INTENTIONAL** | Original assignment specification document | **KEEP** |
| `Dockerfile` | **REQUIRED** | Production container build definition | **KEEP** |
| `docker-compose.yml` | **REQUIRED** | Single-command deployment configuration | **KEEP** |
| `.env.example` | **REQUIRED** | Template for deployment environment variables | **KEEP** |
| `.gitignore` | **REQUIRED** | Repository tracking exclusion rules | **ENHANCE** (add `.dockerignore`, scratch artifacts) |
| `README.md` | **REQUIRED** | User-facing setup, quickstart, and testing documentation | **KEEP** |
| `pyproject.toml` | **REQUIRED** | Python package definition and dependencies | **KEEP** |
| `backend/main.py` | **REQUIRED** | FastAPI entry point and pure ASGI middleware | **KEEP** |
| `backend/agents/*` | **REQUIRED** | AgentRouter, Planner, Evaluator, MultiHop, Fallback, LLM, ParameterResolver | **KEEP** |
| `backend/analytics/*` | **REQUIRED** | ChartSelector, ChartBuilder, InsightEngine, ResultComposer, RootCause, Hypothesis, Anomaly, StatExtractor, ForecastEngine | **KEEP** |
| `backend/api/routes/*` | **REQUIRED** | REST and SSE chat/dashboard API routes | **KEEP** |
| `backend/core/*` | **REQUIRED** | CatalogGuard, Config, Health, SelfVerifier, SessionStore, Validator | **KEEP** |
| `backend/dashboard/*` | **REQUIRED** | DiffEngine, SQLite dashboard Store | **KEEP** |
| `backend/db/*` | **REQUIRED** | Bootstrap, Connection, Loader, Schema.sql | **KEEP** |
| `backend/mcp/*` | **REQUIRED** | Official MCP Server, ClientManager, 6 Analytical Tools | **KEEP** |
| `backend/models/*` | **REQUIRED** | Pydantic DTO schemas (AgentResponse, AnalysisPlan, Evidence, QueryPlan) | **KEEP** |
| `frontend/index.html` | **REQUIRED** | Client application HTML structure | **KEEP** |
| `frontend/app.js` | **REQUIRED** | Client application runtime logic & Chart.js renderer | **KEEP** |
| `frontend/style.css` | **REQUIRED** | Client dark glassmorphic styling system | **KEEP** |
| `docs/BACKEND_DEEP_AUDIT.md` | **REQUIRED (HISTORICAL)** | Deep backend audit record | **KEEP** |
| `docs/FRONTEND_BRIDGE_DEEP_AUDIT.md` | **REQUIRED (HISTORICAL)** | Deep frontend-backend bridge audit record | **KEEP** |
| `docs/HUMAN_QUERY_AUDIT_REPORT.md` | **REQUIRED (HISTORICAL)** | 40-scenario human query audit report | **KEEP** |
| `docs/HUMAN_TESTER_DEBUG_REPORT.md` | **REQUIRED (HISTORICAL)** | Comprehensive 25-section human tester report | **KEEP** |
| `docs/FINAL_RELEASE_QA.md` | **REQUIRED (HISTORICAL)** | Phase 14 production release QA report | **KEEP** |
| `tests/conftest.py` | **REQUIRED** | Pytest fixtures | **KEEP** |
| `tests/test_acceptance_queries.py` | **REQUIRED** | Core acceptance test suite | **KEEP** |
| `tests/test_agent_modes.py` | **REQUIRED** | Agent switching and fallback tests | **KEEP** |
| `tests/test_catalog_guard.py` | **REQUIRED** | Out-of-domain rejection tests | **KEEP** |
| `tests/test_conversational_memory.py` | **REQUIRED** | Multi-turn conversational inheritance tests | **KEEP** |
| `tests/test_deep_audit_regressions.py` | **REQUIRED** | Regression suite for 6 backend defects | **KEEP** |
| `tests/test_diff_engine.py` | **REQUIRED** | Dashboard diff algorithm tests | **KEEP** |
| `tests/test_dynamic_joins.py` | **REQUIRED** | Multi-tool join composer tests | **KEEP** |
| `tests/test_frontend_bridge_contracts.py` | **REQUIRED** | Regression suite for 5 frontend-bridge defects | **KEEP** |
| `tests/test_mcp_contracts.py` | **REQUIRED** | MCP input boundary and error envelope tests | **KEEP** |
| `tests/test_sql_correctness.py` | **REQUIRED** | Ground truth SQL correspondence tests | **KEEP** |
| `tests/test_stat_extractor.py` | **REQUIRED** | Statistical summary extraction tests | **KEEP** |
| `tests/acceptance/__init__.py` | **DEAD / EMPTY** | 0-byte empty package markers from earlier planned test skeleton | **SAFE TO DELETE** |
| `tests/fixtures/__init__.py` | **DEAD / EMPTY** | 0-byte empty package markers from earlier planned test skeleton | **SAFE TO DELETE** |
| `tests/integration/__init__.py` | **DEAD / EMPTY** | 0-byte empty package markers from earlier planned test skeleton | **SAFE TO DELETE** |
| `tests/unit/__init__.py` | **DEAD / EMPTY** | 0-byte empty package markers from earlier planned test skeleton | **SAFE TO DELETE** |
| `scripts/generate_mock_data.py` | **OPTIONAL BUT INTENTIONAL** | Standalone mock data generator for offline testing | **KEEP** |
| `scripts/verify_submission.py` | **REQUIRED** | Official one-command submission verification harness | **KEEP** |
| `scratch/docker_smoke_test.py` | **OPTIONAL BUT INTENTIONAL** | Permanent live container validation test | **KEEP** |
| `scratch/run_human_battery.py` | **OPTIONAL BUT INTENTIONAL** | Permanent adversarial human QA test battery | **KEEP** |
| `scratch/comprehensive_human_qa.py` | **OPTIONAL BUT INTENTIONAL** | Permanent 33-category comprehensive human QA suite | **KEEP** |
| `scratch/benchmark_100_scenarios.py` | **OPTIONAL BUT INTENTIONAL** | Permanent 100-scenario capability benchmark (referenced in docs) | **KEEP** |
| `scratch/run_human_stress_test.py` | **OPTIONAL BUT INTENTIONAL** | Permanent 40-query stress benchmark (referenced in docs) | **KEEP** |
| `scratch/test_9_areas.py` | **OPTIONAL BUT INTENTIONAL** | Permanent 9-area edge validation test (referenced in docs) | **KEEP** |
| `scratch/test_parallel_queries.py` | **OPTIONAL BUT INTENTIONAL** | Permanent concurrency benchmark harness | **KEEP** |
| `scratch/phase_a_validation.py` | **OBSOLETE / ONE-OFF** | Ad-hoc Phase A archive probe (already captured in tests) | **SAFE TO DELETE** |
| `scratch/phase_b_analytical_truth.py` | **OBSOLETE / ONE-OFF** | Ad-hoc Phase B script (fully replaced by test_sql_correctness.py) | **SAFE TO DELETE** |
| `scratch/phase_c_semantic_confusion.py`| **OBSOLETE / ONE-OFF** | Ad-hoc Phase C script (fully replaced by comprehensive_human_qa.py)| **SAFE TO DELETE** |
| `scratch/phase_d_clean_deployment.py` | **OBSOLETE / ONE-OFF** | Ad-hoc Phase D script (fully replaced by docker_smoke_test.py) | **SAFE TO DELETE** |
| `scratch/phase_e_mcp_lifecycle.py` | **OBSOLETE / ONE-OFF** | Ad-hoc Phase E script (fully replaced by test_deep_audit_regressions.py)| **SAFE TO DELETE** |
| `scratch/phase_f_concurrency.py` | **OBSOLETE / ONE-OFF** | Ad-hoc Phase F script (subsumed by test_parallel_queries.py) | **SAFE TO DELETE** |
| `scratch/phase_g_recovery.py` | **OBSOLETE / ONE-OFF** | Ad-hoc Phase G script (subsumed by test_deep_audit_regressions.py) | **SAFE TO DELETE** |
| `scratch/phase_h_frontend_interaction.py`| **OBSOLETE / ONE-OFF**| Ad-hoc Phase H script (subsumed by test_frontend_bridge_contracts.py)| **SAFE TO DELETE** |
| `scratch/phase_i_security_boundary.py` | **OBSOLETE / ONE-OFF**| Ad-hoc Phase I script (subsumed by test_catalog_guard.py) | **SAFE TO DELETE** |
| `scratch/live_human_qa.py` | **DUPLICATE** | Redundant subset of run_human_battery.py | **SAFE TO DELETE** |
| `scratch/inspect_fallback_routing.py`| **OBSOLETE / ONE-OFF** | Ad-hoc manual inspection tool | **SAFE TO DELETE** |
| `scratch/clean_dashboard.py` | **OBSOLETE / ONE-OFF** | Ad-hoc one-line database clean snippet | **SAFE TO DELETE** |
| `scratch/run_benchmark_fallback.py` | **OBSOLETE / ONE-OFF** | 20-line wrapper for benchmark_100_scenarios.py | **SAFE TO DELETE** |
| `scratch/summarize_eval.py` | **OBSOLETE / ONE-OFF** | One-off printer for intelligence_evaluation_results.json | **SAFE TO DELETE** |
| `scratch/test_complex_conversations.py`| **OBSOLETE / ONE-OFF**| Subsumed by test_conversational_memory.py | **SAFE TO DELETE** |
| `scratch/test_mcp_standalone.py` | **OBSOLETE / ONE-OFF** | 19-line ad-hoc client test | **SAFE TO DELETE** |
| `scratch/test_router_trace.py` | **OBSOLETE / ONE-OFF** | 18-line ad-hoc route trace | **SAFE TO DELETE** |
| `scratch/evaluate_chatbot_intelligence.py`| **OBSOLETE / ONE-OFF**| Early iteration superseded by comprehensive_human_qa.py | **SAFE TO DELETE** |
| `scratch/*.json` (benchmark, complex_conversations, human_benchmark, human_qa, intelligence_evaluation) | **GENERATED ARTIFACTS** | Test execution outputs that should not be tracked | **SAFE TO DELETE** |
| `__pycache__/*` | **GENERATED ARTIFACTS** | Compiled Python bytecode | **SAFE TO REMOVE** |
