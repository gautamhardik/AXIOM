# Testing Strategy & Definition of Done

This document specifies the verification framework, test suites, and strict criteria for feature completion.

---

## 1. Test Architecture & Directory Structure

`
tests/
├── unit/
│   ├── test_parameter_resolver.py
│   ├── test_query_plan_validator.py
│   ├── test_chart_selector.py
│   ├── test_diff_engine.py
│   └── test_result_composer.py
├── integration/
│   ├── test_mcp_server.py
│   ├── test_mcp_client.py
│   ├── test_sql_correctness.py
│   └── test_dashboard_api.py
├── acceptance/
│   ├── test_10_sample_queries.py
│   └── test_guardrails.py
└── fixtures/
    └── sample_orders.sql
`

---

## 2. Test Suites

### Suite 1: Independent SQL Correctness (tests/integration/test_sql_correctness.py)
- Executes independent, handwritten reference SQL queries directly against SQLite.
- Asserts that MCP tool metrics match reference SQL with ratio == 1.0 (revenue, order counts, delivery days, review averages).
- Asserts that multi-item orders do NOT produce join multiplication.

### Suite 2: MCP Contract Tests (tests/integration/test_mcp_server.py)
- Verifies input validation on all 6 tools.
- Rejects negative limits, illegal state codes, and inverted date ranges with INVALID_INPUT.
- Verifies structured JSON error returns without uncaught exceptions.

### Suite 3: 10-Query Acceptance Tests (tests/acceptance/test_10_sample_queries.py)
Tests all 10 required queries from the assignment:
1. 'Show monthly revenue trend for 2017' -> line
2. 'Which product categories generate the most revenue?' -> horizontal_bar (DESC)
3. 'Which states have the worst delivery performance?' -> horizontal_bar (ASC)
4. 'What share of payments are credit card vs boleto?' -> donut
5. 'Top 10 sellers by revenue in Sao Paulo' -> horizontal_bar (state: SP)
6. 'Show review score distribution for electronics' -> stacked_horizontal_bar
7. 'Compare review scores across the top 5 categories by order volume' -> ambiguous (Primary: Vertical Bar, Alt: Vertical Bar)
8. 'Show monthly orders and average review score together for 2017' -> dual_axis_line
9. 'Do sellers with faster delivery get better reviews?' -> scatter (N >= 10)
10. 'Show delivery delay and review score side by side by state' -> ambiguous (Primary: Vertical Bar, Alt: Vertical Bar)

### Suite 4: Guardrail & Resilience Tests (tests/acceptance/test_guardrails.py)
- Out-of-scope query refusal (stock prices, demographics) without generating a chart.
- Empty query results handled with clear empty-state notification.
- LLM timeout / unavailability triggering seamless fallback to FallbackAgent.
- MCP tool timeout returning partial results and naming the failed tool.

---

## 3. Definition of Done (DoD)

A task or feature is considered DONE only when all of the following eight (8) conditions are met:
1. **Implementation Complete**: The code is written and adheres to CONVENTIONS.md.
2. **Relevant Tests Pass**: New unit, integration, or acceptance tests pass locally via pytest.
3. **Zero Regressions**: All previously passing tests continue to pass.
4. **No Invariant Violations**: The code adheres strictly to DO_NOT_CHANGE.md.
5. **Documentation Updated**: Relevant inline docstrings and architectural notes updated.
6. **STATE.md Updated**: Current progress and milestone status reflected in .ai/STATE.md.
7. **TASKS.md Updated**: Task marked [x] in .ai/TASKS.md.
8. **CHANGELOG.md Updated**: Meaningful additions recorded in .ai/CHANGELOG.md.
