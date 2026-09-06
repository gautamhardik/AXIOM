# Project Identity

- **Project Name**: E-Commerce Sales Analytics Chatbot (Chart Builder with Pinnable Dashboard)
- **Project Purpose**: An AI-powered conversational sales analytics system that translates natural language queries on Brazilian e-commerce data (Olist dataset) into structured analytical insights, interactive Chart.js visualizations, and a persistent, refreshable pinned dashboard with significant change detection.
- **Primary Domain**: AI Engineering / Generative AI / Agentic Analytics
- **Secondary Domains**: Data Analytics / Data Engineering
- **Target User**: E-commerce analysts querying order trends, product performance, seller metrics, customer reviews, payments, and delivery performance without writing manual SQL or spreadsheet formulas.
- **High-Level Architecture**: Single-command Dockerized application (docker compose up) featuring a FastAPI backend, official Python Model Context Protocol (MCP) tool server, swappable ILLMAgent (LLM-backed with Gemini tool calling + deterministic rule-based fallback), SQLite analytics engine (olist.db in WAL mode), and a responsive split-view frontend (Chat + Pinnable Dashboard).
- **Core User Workflow**:
  1. Analyst enters a natural language question (or clicks a preset query chip).
  2. Backend resolves query parameters deterministically (ParameterResolver) and routes to the active agent (LLMAgent or FallbackAgent).
  3. Agent emits a validated QueryPlan executed against official MCP tools over SQLite.
  4. Structured tabular data is composed (ResultComposer), a deterministic chart type is selected based on data shape (ChartSelector), and Chart.js config + one-sentence insight are synthesized.
  5. Analyst views visualization and pins it to the persistent dashboard.
  6. Analyst can refresh pinned charts; the backend re-runs the query and flags statistically significant changes (DiffEngine).
- **Current Implementation Phase**: Phase 0 — Project Memory, Repository Structure & Infrastructure Setup (Implementation has not started).
- **Architectural Directive**: **Do not redesign the architecture unless explicitly instructed by the user.**

## References to Project Memory Files
- [.ai/SPEC.md](.ai/SPEC.md) — Authoritative functional & architectural specification.
- [.ai/ARCHITECTURE.md](.ai/ARCHITECTURE.md) — Detailed layer responsibilities and dependency graph.
- [.ai/DO_NOT_CHANGE.md](.ai/DO_NOT_CHANGE.md) — Frozen architectural invariants.
- [.ai/DECISIONS.md](.ai/DECISIONS.md) — Architectural Decision Records (ADRs).
- [.ai/STATE.md](.ai/STATE.md) — Live project status, milestones, and blockers.
- [.ai/TASKS.md](.ai/TASKS.md) — Prioritized implementation backlog.
- [.ai/CONVENTIONS.md](.ai/CONVENTIONS.md) — Coding conventions, typing, and dependency rules.
- [.ai/TESTING.md](.ai/TESTING.md) — Test requirements, strategy, and Definition of Done.
- [.ai/CHANGELOG.md](.ai/CHANGELOG.md) — Chronological history of project changes.
- [.ai/WORKLOG.md](.ai/WORKLOG.md) — Session-by-session developer log.
