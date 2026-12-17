# AXIOM — ask the Olist data in plain English

AXIOM is a chat-style analytics assistant for the public [Olist Brazilian e-commerce dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) (about 99k orders, Sep 2016 – Aug 2018). You type a business question; it answers with a short narrative, KPI tiles, a chart, the result table and the exact SQL that produced it.

It runs fully offline. An LLM is optional: when a provider key is configured it is used only to plan questions the rules engine cannot map and to rephrase answers, and every number in an LLM-written answer must match the computed results or the answer is discarded.

## Demo

Previous version: https://github.com/user-attachments/assets/3f101a3d-b2e1-49ee-883e-bff0c9e6720c

## What it can answer

| Area | Examples |
| :--- | :--- |
| Trends | "monthly revenue in 2017", "orders by day of week", "which month had the highest revenue" |
| Rankings | "top 10 categories by revenue", "top 10 lowest rated categories", "fastest sellers with at least 100 orders" |
| Geography | "revenue for SP and RJ", "revenue in the northeast", "cheapest shipping states" |
| Delivery | "which states have the worst on-time delivery", "how many late orders in 2017", "how late are late deliveries" |
| Reviews | "review score distribution for electronics", "most reviewed categories" |
| Payments | "credit card vs boleto", "how many installments do buyers use" |
| Customers | "repeat purchase rate within 60 days", "repeat rate by first-purchase month" |
| Comparisons | "revenue 2017 vs 2018", "why did revenue drop in 2018?", "which categories are growing fastest" |
| Relationships | "do sellers with faster delivery get better reviews?" (Pearson and Spearman with p-values) |
| Orders | "how many orders were canceled" |

Follow-ups keep context: after "top 10 categories by revenue" you can ask "by orders", "only in 2018", "show the slowest 5" or "remove all filters".

Questions outside the data (profit, marketing spend, forecasts, demographics) get a clear explanation of what the dataset does not contain instead of a made-up answer.

## Quick start

### Docker

```bash
docker compose up --build
```

Open http://localhost:8000. On first start the container builds `data/olist.db` from the CSVs in `data/raw/`. If they are missing it downloads the dataset with the Kaggle CLI, which needs `KAGGLE_USERNAME` and `KAGGLE_KEY` in `.env`.

### Local Python (3.11+)

```bash
python -m venv .venv
.venv/bin/pip install -e ".[dev,data]"            # Windows: .venv\Scripts\pip
kaggle datasets download olistbr/brazilian-ecommerce -p data/raw --unzip
python -m backend.db.setup                          # builds data/olist.db
uvicorn backend.main:app --port 8000
```

`python -m backend.db.setup` uses CSVs already in `data/raw/` or downloads them with the Kaggle CLI.

## Configuration

Copy `.env.example` to `.env`. Every setting is optional.

| Variable | Default | Meaning |
| :--- | :--- | :--- |
| `AGENT_MODE` | `auto` | `auto` uses an LLM when a key is set; `offline` never calls one |
| `GROQ_API_KEY`, `NVIDIA_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY` | empty | OpenAI-compatible providers, tried in `LLM_PROVIDER_ORDER` |
| `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` | empty | any other OpenAI-compatible endpoint (vLLM, Ollama, LM Studio) |
| `LLM_TIMEOUT_SECONDS` | `12` | per-request timeout; a failing provider is skipped for 60 s |
| `RATE_LIMIT_PER_MINUTE` | `60` | per client IP; `0` disables |
| `CORS_ORIGINS` | empty | extra origins allowed to call the API (empty = same origin only) |
| `TRUST_PROXY_HEADERS` | `false` | read the client IP from `X-Forwarded-For` and the scheme from `X-Forwarded-Proto` (only behind your own proxy; without it every visitor behind the proxy shares one rate-limit bucket) |
| `DATA_DIR` | `data` | where `olist.db`, `app.db` and `raw/` live |
| `DATABASE_URL` | empty | Postgres URL (e.g. Neon, pooled endpoint) for conversation turns and pins; empty = SQLite `app.db` in `DATA_DIR` |

## Deploy on Vercel

The live demo runs on Vercel with a Neon Postgres database: https://axiom-seven-lovat.vercel.app

- `app.py` is the Vercel entrypoint. On a cold start it unpacks `deploy/olist.runtime.db.gz` into `/tmp` (about 1 s): a slim copy of the database with only the tables the app queries (55 MB, under Vercel's upload limit).
- `vercel.json` bundles that file with the function; `.vercelignore` keeps the full `data/` folder, tests and docs out of the upload.
- Set `DATABASE_URL` in the Vercel project to a Postgres URL (Neon's pooled connection string). Without it, conversation turns and pins live in `/tmp` and are lost when an instance is recycled, so follow-up questions can lose their context.
- Pushes to `master` deploy automatically. If the dataset changes, rebuild the slim copy and the start-screen snapshot (`public/assets/data/info.json`, which lets the page draw before the server wakes) with one command, then commit both:

```bash
python deploy/build_runtime_db.py   # needs data/olist.db
```

To deploy from your machine instead: `vercel deploy --prod`.

## How it works

```
question ─▶ parser (slots: metric, grouping, dates, states, categories, limit, direction)
         └▶ [LLM tool call, only if the parser cannot map it]
              ─▶ tool (parameterised SQL over fact tables)
                   ─▶ presenter (narrative, KPIs, chart spec, table — all computed from rows)
                        ─▶ [LLM rephrasing, kept only if every number is grounded]
                             ─▶ SSE stream to the browser
```

- **Data model.** `backend/db/loader.py` loads the CSVs (empty cells become NULL) and builds two derived tables: `fact_orders` (one row per order: revenue, freight, payments, average review, delivery days, late flag) and `fact_items` (one row per item with English category and seller state). Every query reads these, so multi-item orders, split payments and duplicate reviews are never double-counted.
- **Definitions.** Revenue is the sum of item prices on delivered orders, excluding freight. Date filters use the purchase date and include the end date. "On time" means delivered on or before the estimated date (by calendar day). Customers are distinct `customer_unique_id`s.
- **Tools.** 12 tools in `backend/tools/registry.py`: order trends, category / seller / state rankings, delivery performance, review analysis, payment breakdown, customer retention, relationship analysis, period comparison, order status and dataset metadata. SQL is assembled only from whitelisted fragments; user values are always bound parameters. Connections are read-only, with a 15 s query deadline and a concurrency cap.
- **LLM safety.** The LLM never writes SQL. Its narrative is buffered and checked before anything is shown: any number that does not appear in the results rejects it, and the rules-engine answer is used instead.
- **Pinned board.** Answers can be pinned; a pin stores the plan together with the last computed answer, and can be re-run against the database to show what changed. Pins are scoped to a per-browser workspace id.
- **MCP.** The same tools are available to any MCP client over stdio: `python -m backend.mcp.server`.

## API

| Method | Path | Purpose |
| :--- | :--- | :--- |
| POST | `/api/chat/stream` | answer as Server-Sent Events: `stage`, `result`, `delta`, `done`, `error` |
| POST | `/api/chat/query` | the same answer as one JSON object |
| GET / POST / DELETE | `/api/pins`, `/api/pins/{id}`, `POST /api/pins/{id}/refresh` | pinned board |
| GET | `/api/info`, `/api/health` | dataset summary, starter questions, LLM status |

Requests carry an `X-Workspace-Id` header (any UUID-like string). The OpenAPI schema is at `/api/openapi.json`.

## Tests

```bash
pytest -q
ruff check . && ruff format --check .
```

- `tests/test_tools.py` runs every tool on a small synthetic dataset whose expected values are worked out by hand, including the traps that break naive SQL (multi-item orders, split payments, two reviews on one order, a cancelled order, an order at 23:30 on the last day of a month).
- `tests/test_parser.py` maps about 50 phrasings and several follow-up chains to the expected tool and arguments.
- `tests/test_api.py` covers streaming, pins, validation, security headers and rate limiting.
- `tests/test_llm.py` uses a mocked provider to check failover and that invented numbers never reach the user.
- `tests/test_realdata.py` compares tool output with independent SQL on the raw tables of the full dataset (skipped when `data/olist.db` is absent, as in CI).

## Project layout

```
backend/
  db/        loader, fact-table SQL, read-only connections
  tools/     metrics engine, analytics tools, statistics, tool registry
  engine/    question parser, presenter, suggestions, pipeline
  llm/       OpenAI-compatible client with failover, prompts, grounding check
  api/       FastAPI routes (chat, pins) and dependencies
  mcp/       MCP stdio server
  main.py    app, security headers, rate limit, static files
public/      static single-page UI (vanilla ES modules, Chart.js, three.js; no build step)
tests/       pytest suite
docs/        project chronicle (status, decisions, results)
```

## Limitations

- The data ends on 29 Aug 2018, and 2016 has only a few hundred orders. Relative dates ("last month") are read relative to the end of the data, and comparisons involving 2018 are cut to the same months in both periods.
- Correlations are observational. The app says so in every relationship answer.
- Only the questions the parser or the optional LLM planner can map to a tool are answered; there is no free-form SQL.

## Data and credits

- Dataset: Olist, [Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), CC BY-NC-SA 4.0.
- Libraries: FastAPI, Uvicorn, Pydantic, httpx, MCP Python SDK, Chart.js (MIT), three.js (MIT). Fonts: Outfit and Geist Mono (SIL Open Font License; licence texts in `public/assets/fonts/`). Third-party notices: `public/assets/vendor/THIRD_PARTY_LICENSES.txt`.

## License

MIT, see [LICENSE](LICENSE).
