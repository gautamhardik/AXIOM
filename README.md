<div align="center">

<img src="docs/media/banner.webp" alt="Axiom: ask your data anything" width="100%">

<br>

**Ask a business question in plain English. Get the answer, the chart, the table and the exact SQL behind every number.**

<br>

[![Live demo](https://img.shields.io/badge/Live_demo-axiom--seven--lovat.vercel.app-14b8a6?style=for-the-badge&logo=vercel&logoColor=white)](https://axiom-seven-lovat.vercel.app)

[![CI](https://github.com/gautamhardik/AXIOM/actions/workflows/ci.yml/badge.svg)](https://github.com/gautamhardik/AXIOM/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-0f766e?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-SQLite%20%7C%20Postgres-0f766e?logo=fastapi&logoColor=white)
![MCP](https://img.shields.io/badge/MCP-12%20tools-0f766e)
[![License: MIT](https://img.shields.io/badge/license-MIT-0f766e)](LICENSE)

[**Try it**](https://axiom-seven-lovat.vercel.app) · [What it answers](#what-it-can-answer) · [Quick start](#quick-start) · [How it works](#how-it-works) · [Deploy](#deploy-on-vercel) · [API](#api)

<br>

<img src="docs/media/preview.webp" alt="Axiom answering a question: typing a question, then a chart splitting a revenue change into the categories that drove it" width="88%">

</div>

<br>

## Why Axiom

Axiom is a chat-style analytics assistant for the public [Olist Brazilian e-commerce dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce): **99,441 orders** from Sep 2016 to Aug 2018.

<table>
<tr>
<td width="33%" valign="top">

### 🧮 Every number from SQL
Answers come from parameterised SQL over two fact tables. Nothing is estimated or written by a model. Multi-item orders, split payments and duplicate reviews are never double-counted.

</td>
<td width="33%" valign="top">

### 🔍 Shows its work
Each answer comes with a short narrative, KPI tiles, a chart, the result table and the **exact SQL** that produced it, plus the definition of every metric used.

</td>
<td width="33%" valign="top">

### 🔌 Runs offline
No API keys needed. A language model is optional. If configured, it only plans unusual questions and rephrases answers, and any reply with a number that isn't in the results is thrown away.

</td>
</tr>
</table>

<br>

## A look inside

<table>
<tr>
<td width="50%"><img src="docs/media/start-dark.webp" alt="Start screen, dark theme, with a 3D ring of monthly orders"></td>
<td width="50%"><img src="docs/media/start-light.webp" alt="Start screen, light theme"></td>
</tr>
<tr>
<td align="center"><sub><b>Start screen.</b> The ring is built from the data: one bar per month of delivered orders, Jan 2017 to Aug 2018.</sub></td>
<td align="center"><sub><b>Light or dark.</b> Pointing at an example question lights up the months it covers.</sub></td>
</tr>
<tr>
<td width="50%"><img src="docs/media/answer-why.webp" alt="Revenue May 2018 vs April 2018 split by category, with gains in teal and losses in orange"></td>
<td width="50%"><img src="docs/media/answer-chart.webp" alt="Top 10 categories by revenue in November 2017 as a bar chart"></td>
</tr>
<tr>
<td align="center"><sub><b>Ask why.</b> A change is split into the categories that drove it.</sub></td>
<td align="center"><sub><b>Rankings.</b> KPI tiles, the chart and suggested follow-ups.</sub></td>
</tr>
<tr>
<td width="50%"><img src="docs/media/answer-sql.webp" alt="The SQL tab showing the exact query and metric definitions"></td>
<td width="50%" align="center"><img src="docs/media/mobile.webp" alt="Axiom on a phone" width="34%"></td>
</tr>
<tr>
<td align="center"><sub><b>The SQL tab.</b> The exact query, with the definition of each metric.</sub></td>
<td align="center"><sub><b>On a phone.</b> The full app down to 375 px wide.</sub></td>
</tr>
</table>

<br>

## What it can answer

| Area | Try asking |
| :--- | :--- |
| 📈 **Trends** | "monthly revenue in 2017" · "orders by day of week" · "which month had the highest revenue" |
| 🏆 **Rankings** | "top 10 categories by revenue" · "top 10 lowest rated categories" · "fastest sellers with at least 100 orders" |
| 🗺️ **Geography** | "revenue for SP and RJ" · "revenue in the northeast" · "cheapest shipping states" |
| 🚚 **Delivery** | "which states have the worst on-time delivery" · "how many late orders in 2017" · "how late are late deliveries" |
| ⭐ **Reviews** | "review score distribution for electronics" · "most reviewed categories" |
| 💳 **Payments** | "credit card vs boleto" · "how many installments do buyers use" |
| 🔁 **Customers** | "repeat purchase rate within 60 days" · "repeat rate by first-purchase month" |
| ⚖️ **Comparisons** | "revenue 2017 vs 2018" · "why did revenue drop in 2018?" · "which categories are growing fastest" |
| 🔗 **Relationships** | "do sellers with faster delivery get better reviews?" (Pearson and Spearman, with p-values) |
| 📦 **Orders** | "how many orders were canceled" |

**Follow-ups keep context.** After "top 10 categories by revenue" you can ask "by orders", "only in 2018", "show the slowest 5" or "remove all filters".

**It says what it can't answer.** Questions outside the data (profit, marketing spend, forecasts, demographics) get a clear explanation of what the dataset doesn't contain, never a made-up number.

<br>

## Quick start

### Docker

```bash
docker compose up --build
```

Open **http://localhost:8000**. On first start the container builds `data/olist.db` from the CSVs in `data/raw/`. If they are missing, it downloads the dataset with the Kaggle CLI, which needs `KAGGLE_USERNAME` and `KAGGLE_KEY` in `.env`.

### Local Python (3.11+)

```bash
python -m venv .venv
.venv/bin/pip install -e ".[dev,data]"            # Windows: .venv\Scripts\pip
kaggle datasets download olistbr/brazilian-ecommerce -p data/raw --unzip
python -m backend.db.setup                          # builds data/olist.db
uvicorn backend.main:app --port 8000
```

`python -m backend.db.setup` uses CSVs already in `data/raw/`, or downloads them with the Kaggle CLI.

<br>

## How it works

```mermaid
flowchart LR
    Q([Question]) --> P["Parser<br/>metric, grouping, dates,<br/>states, categories, limit"]
    P -- mapped --> T["Tool<br/>parameterised SQL<br/>over fact tables"]
    P -. "not mapped (optional)" .-> L["LLM planner<br/>picks a tool,<br/>never writes SQL"]
    L -.-> T
    T --> R["Presenter<br/>narrative, KPIs, chart,<br/>table, SQL"]
    R -- "rules-engine text" --> S([Streamed to the browser])
    R -. "LLM rephrasing (optional)" .-> G{"Every number<br/>in the results?"}
    G -- yes --> S
    G -- "no: rules text is used" --> S
```

- **Data model.** `backend/db/loader.py` loads the CSVs (empty cells become NULL) and builds two derived tables. `fact_orders` has one row per order: revenue, freight, payments, average review, delivery days and a late flag. `fact_items` has one row per item, with the English category and seller state. Every query reads these.
- **Definitions.**
  - *Revenue* is the sum of item prices on delivered orders, excluding freight.
  - Date filters use the purchase date and include the end date.
  - *On time* means delivered on or before the estimated date (by calendar day).
  - *Customers* are distinct `customer_unique_id`s.
- **Tools.** 12 tools in `backend/tools/registry.py`:
  - order trends
  - category, seller and state rankings
  - delivery performance and review analysis
  - payment breakdown and customer retention
  - relationship analysis and period comparison
  - order status and dataset metadata

  SQL is assembled only from whitelisted fragments, and user values are always bound parameters. Connections are read-only, with a 15 s query deadline and at most 4 concurrent queries per process.
- **LLM safety.** The LLM never writes SQL. Its narrative is buffered and checked before anything is shown. Any number that doesn't appear in the results rejects it, and the rules-engine answer is used instead.
- **Pinned board.** Answers can be pinned. A pin stores the plan with the last computed answer, and can be re-run to show what changed. Pins are scoped to a per-browser workspace id.
- **MCP.** The same 12 tools are available to any MCP client over stdio: `python -m backend.mcp.server`.

<br>

## Deploy on Vercel

The [live demo](https://axiom-seven-lovat.vercel.app) runs on Vercel, with a Neon Postgres database for conversation state.

| Piece | What it does |
| :--- | :--- |
| `public/` | The single-page UI. Vercel serves it from its CDN, so the page appears without waiting for the server. |
| `public/assets/data/info.json` | A static copy of the start-screen data (order count, examples, monthly series). The page draws it at once, then confirms with the live `/api/info`. |
| `app.py` | The Vercel entrypoint. On a cold start it unpacks `deploy/olist.runtime.db.gz` into `/tmp` (about 1 s). |
| `deploy/olist.runtime.db.gz` | A slim copy of the database with only the 7 tables the app queries (55 MB; tests check it answers identically to the full one). |
| `DATABASE_URL` | Neon's pooled connection string. Conversation turns and pins live there, so follow-up questions keep their context across serverless instances. |

Pushes to `master` deploy automatically. If the dataset changes, rebuild the slim database and the start-screen snapshot with one command, then commit both:

```bash
python deploy/build_runtime_db.py   # needs data/olist.db
```

To deploy from your own machine instead: `vercel deploy --prod`.

<br>

## Configuration

Copy `.env.example` to `.env`. Every setting is optional.

<details>
<summary><b>All settings</b></summary>

<br>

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

</details>

<br>

## API

| Method | Path | Purpose |
| :--- | :--- | :--- |
| `POST` | `/api/chat/stream` | answer as Server-Sent Events: `stage`, `result`, `delta`, `done`, `error` |
| `POST` | `/api/chat/query` | the same answer as one JSON object |
| `GET` `POST` `DELETE` | `/api/pins`, `/api/pins/{id}`, `POST /api/pins/{id}/refresh` | pinned board |
| `GET` | `/api/info`, `/api/health` | dataset summary, starter questions, LLM and store status |

Requests carry an `X-Workspace-Id` header (any UUID-like string). The OpenAPI schema is at `/api/openapi.json`.

<br>

## Tests

```bash
pytest -q
ruff check . && ruff format --check .
```

| Suite | What it proves |
| :--- | :--- |
| `test_tools.py` | Every tool on a small synthetic dataset with hand-worked answers, including the traps that break naive SQL: multi-item orders, split payments, two reviews on one order, a cancelled order, an order at 23:30 on the last day of a month |
| `test_parser.py` | About 50 phrasings and several follow-up chains map to the right tool and arguments |
| `test_api.py` | Streaming, pins, validation, security headers and rate limiting |
| `test_llm.py` | With a mocked provider: failover, and invented numbers never reach the user |
| `test_store.py` | Conversation turns and pins behave the same on SQLite and Postgres |
| `test_runtime_db.py` | The slim deployed database answers identically to the full one; the start-screen snapshot matches the live endpoint |
| `test_realdata.py` | Tool output vs independent SQL on the raw tables of the full dataset (skipped when `data/olist.db` is absent, as in CI) |

CI runs lint and tests on Python 3.11, 3.12 and 3.13, then builds the Docker image.

<br>

## Project layout

```
backend/
  db/        loader, fact-table SQL, read-only connections
  tools/     metrics engine, analytics tools, statistics, tool registry
  engine/    question parser, presenter, suggestions, pipeline
  llm/       OpenAI-compatible client with failover, prompts, grounding check
  api/       FastAPI routes (chat, pins) and dependencies
  core/      settings, conversation and pin store (SQLite or Postgres)
  mcp/       MCP stdio server
  main.py    app, security headers, rate limit, static files
public/      single-page UI (vanilla ES modules, Chart.js, three.js; no build step)
deploy/      scripts that build the slim database and start-screen snapshot for Vercel
app.py       Vercel entrypoint
tests/       pytest suite
docs/        project chronicle and README media
```

<br>

## Limitations

- The data ends on 29 Aug 2018, and 2016 has only a few hundred orders. Relative dates ("last month") are read relative to the end of the data, and comparisons involving 2018 are cut to the same months in both periods.
- Correlations are observational. The app says so in every relationship answer.
- Only questions that the parser or the optional LLM planner can map to a tool are answered. There is no free-form SQL.

<br>

## Data and credits

- **Dataset:** Olist, [Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), CC BY-NC-SA 4.0.
- **Libraries:** FastAPI, Uvicorn, Pydantic, httpx, psycopg, MCP Python SDK, Chart.js (MIT), three.js (MIT).
- **Fonts:** Outfit and Geist Mono (SIL Open Font License; licence texts in `public/assets/fonts/`).
- **Third-party notices:** `public/assets/vendor/THIRD_PARTY_LICENSES.txt`.

## License

MIT, see [LICENSE](LICENSE).

<div align="center">
<br>
<a href="https://axiom-seven-lovat.vercel.app"><b>Open the live demo →</b></a>
<br><br>
</div>
