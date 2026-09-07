# E-Commerce Sales Analytics Chatbot

An AI-powered dashboard and API for analyzing the Olist E-commerce dataset. 

## Features
- **Dual-Agent Architecture**: 
  - `LLMAgent` dynamically routes queries via Gemini 2.0 native tool-calling.
  - `FallbackAgent` utilizes deterministic regex-based fallback ensuring safe, hallucination-free querying.
- **8-Level Chart Precedence Tree**: Automatically selects the most mathematically and semantically correct chart representation (line, bar, scatter, donut, dual-axis line, etc.) using Chart.js 4.x formats.
- **Dashboard Refresh & Diff Engine**: Dashboard widgets can be refreshed. A `DiffEngine` detects mathematically significant changes (`relative_diff >= 0.05`, Jaccard distance shifts) alerting users via badges.
- **Safe Execution**: SQL schemas are frozen, queries are paramterized, and out-of-domain guardrails prevent off-topic generations.

## Quick Start
1. Place dataset CSVs in `data/raw/` or run `python -m backend.db.loader`.
2. Start server: `uvicorn backend.main:app --port 8000` or `docker compose up --build`
3. View frontend at `http://localhost:8000`.

## Testing
Run the complete automated test suite (44 tests):
```bash
pytest tests/ -v
```

To run deep benchmarks and human QA battery:
```bash
python tests/benchmarks/benchmark_100_scenarios.py
python tests/benchmarks/comprehensive_human_qa.py
python tests/benchmarks/docker_smoke_test.py
```

## Repository Structure
- `backend/`: FastAPI server, multi-agent planners, MCP tools, and SQLite models.
- `frontend/`: Single-page analytics interface (HTML, CSS, Chart.js app.js).
- `tests/`: 44 regression and integration tests, plus `tests/benchmarks/` for load and stress testing.
- `scripts/`: Data generation and submission verification utilities.
- `docs/`: System documentation, audit logs (`docs/audits/`), and specifications (`docs/specs/`).
- `data/`: SQLite databases (`olist.db`, `dashboard.db`) and raw Olist CSVs (`data/raw/`).

