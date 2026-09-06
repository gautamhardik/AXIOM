# Coding & Engineering Conventions

All contributors and AI agents must adhere to these conventions. Avoid duplicate utilities and unnecessary dependencies.

---

## 1. Python Guidelines
- **Python Version**: Python 3.11+
- **Type Annotations**: Mandatory type hints on all function signatures (def func(param: str) -> ReturnType:).
- **Pydantic v2**: Use pydantic.BaseModel with model_config = ConfigDict(frozen=True) for immutable DTOs and value objects.
- **Naming Conventions**:
  - Modules & Packages: snake_case (e.g. 
esult_composer.py)
  - Classes: PascalCase (e.g. ResultComposer, ChartSelector)
  - Functions & Methods: snake_case (e.g. get_order_trends())
  - Constants: UPPER_SNAKE_CASE (e.g. DEFAULT_TIMEOUT_SECONDS)
- **Async First**: All I/O operations (FastAPI endpoints, MCP client communications, SQLite async queries where applicable) must be async-safe.

---

## 2. SQL & Database Conventions
- **Dialect**: SQLite 3 with WAL journal mode.
- **SQL Formatting**: Keywords in uppercase (SELECT, FROM, WHERE, GROUP BY, ORDER BY, WITH).
- **CTE Invariant**: Complex queries joining multiple dimensions must use Common Table Expressions (WITH ... AS (...)) to aggregate each dimension at its native grain prior to joining.
- **Explicit Columns**: Never use SELECT * in analytical queries; explicitly name required columns.
- **Aliases**: Use descriptive table aliases (o for orders, i for order_items, p for products, 
 for order_reviews).

---

## 3. Error Handling Conventions
- **No Unhandled Exceptions**: MCP tools must catch internal errors and return structured error envelopes:
  `python
  {
      'success': False,
      'data': None,
      'error': {
          'code': 'INVALID_INPUT',
          'message': 'Parameter limit must be between 1 and 100.'
      },
      'metadata': {}
  }
  `
- **Standardized Error Codes**: INVALID_INPUT, INVALID_DATE_RANGE, INVALID_STATE, INVALID_CATEGORY, EMPTY_RESULT, QUERY_TIMEOUT, DATABASE_ERROR, UNSUPPORTED_OPERATION, MCP_UNAVAILABLE.

---

## 4. API & JSON Conventions
- **Endpoints**: RESTful path naming (/api/chat, /api/dashboard/pinned).
- **Separation of Concerns**: Endpoints must never execute raw SQL or perform data shaping. They delegate directly to agents and domain services.
- **Data Serialization**: Return ISO-8601 strings for timestamps (YYYY-MM-DD or YYYY-MM-DDTHH:MM:SSZ).

---

## 5. Frontend Conventions
- **Vanilla Modern JavaScript**: ES6+ modules, clean asynchronous etch() handling.
- **No Heavy Frameworks**: Do not introduce React, Next.js, or Vue unless explicitly instructed by the user.
- **Canvas Lifecycle**: Always destroy previous Chart.js instances before re-rendering (chartInstance.destroy()) to prevent canvas memory leaks.
- **Element IDs**: All interactive elements (inputs, buttons, cards) must have descriptive, unique IDs for testing.

---

## 6. Dependency Rules
- **Prohibited Dependencies**: LangChain, LlamaIndex, ChromaDB, Pinecone, Celery, Redis, SQLAlchemy (use lightweight sqlite3), WebSockets (use standard HTTP).
- **Approved Dependencies**: astapi, uvicorn, pydantic, mcp, google-genai (or google-generativeai), httpx, pytest, pytest-asyncio.
