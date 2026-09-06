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
1. Place dataset zip in `data/raw/` or run `backend.db.bootstrap`.
2. Start server: `python -m uvicorn backend.main:app --reload`
3. View frontend at `http://localhost:8000`.

## Testing
Run the complete testing suite via `pytest`:
- `test_acceptance_queries.py`: Tests the 10 Gold Standard queries.
- `test_agent_modes.py`: Validates LLM and Fallback modes failover.
- `test_sql_correctness.py`: Checks exact numeric match rules.
- `test_mcp_contracts.py`: Validates the MCP tools schema.
- `test_diff_engine.py`: Tests dashboard state differentiation math.
