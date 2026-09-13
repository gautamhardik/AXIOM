# 🚀 AXIOM — Ask. Analyze. Understand.

[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688.svg?style=flat&logo=FastAPI&logoColor=white)](https://fastapi.tiangolo.com)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg?style=flat&logo=python&logoColor=white)](https://www.python.org/)
[![MCP](https://img.shields.io/badge/Model_Context_Protocol-Official_SDK-8A2BE2.svg?style=flat)](https://modelcontextprotocol.io/)
[![Chart.js](https://img.shields.io/badge/Chart.js-4.4+-FF6384.svg?style=flat&logo=chartdotjs&logoColor=white)](https://www.chartjs.org/)
[![License](https://img.shields.io/badge/License-MIT-green.svg?style=flat)](LICENSE)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED.svg?style=flat&logo=docker&logoColor=white)](Dockerfile)

> **AXIOM — An AI-powered analytical copilot for exploring, reasoning over, and understanding business data.**  
> Built over the Brazilian Olist E-Commerce Dataset (~100k real orders, 2016–2018), AXIOM translates complex natural language business questions into deterministic execution plans, queries transactional databases via Model Context Protocol (MCP) tools, conducts statistical hypothesis validation in a Python sandbox, and renders interactive Chart.js visualizations with live pinnable executive dashboards.

---

## 📑 Table of Contents
1. [Key Capabilities](#-key-capabilities)
2. [Architecture Overview](#-architecture-overview)
3. [Quick Start (One Command)](#-quick-start-one-command)
4. [5-Query Interactive Walkthrough](#-5-query-interactive-walkthrough)
5. [Interactive Visualizations & Contextual Popovers](#-interactive-visualizations--contextual-popovers)
6. [Dynamic & Validated Follow-Up Engine](#-dynamic--validated-follow-up-engine)
7. [Deterministic Chart Selection Engine](#-deterministic-chart-selection-engine)
8. [LLM Multi-Tier Failover & Fallback Architecture](#-llm-multi-tier-failover--fallback-architecture)
9. [Semantic Ontology & CatalogGuard](#-semantic-ontology--catalogguard)
10. [Pinnable Executive Dashboard & DiffEngine](#-pinnable-executive-dashboard--diffengine)
11. [Automated Verification & Testing](#-automated-verification--testing)
12. [REST & Server-Sent Events (SSE) API Reference](#-rest--server-sent-events-sse-api-reference)
13. [Project Directory Layout](#-project-directory-layout)

---
## 🎬 Demo


https://github.com/user-attachments/assets/3f101a3d-b2e1-49ee-883e-bff0c9e6720c



## 💡 Key Capabilities

- **Zero-Hallucination Query Routing**: Built on an approved schema ontology with `CatalogGuard` preventing out-of-domain hallucinations (e.g., rejecting queries about Google Ads spend, CAC, or profit margins with transparent domain context).
- **Human-Analyst Synthesis Persona**: Translates verified metrics into a natural, executive-grade narrative (prose explanation, key turning points, and grounded next steps) rather than rigid, template-driven chatbot outputs.
- **Contextual Chart Investigation Popovers**: Clicking any point on a chart opens a tailored menu of deep-dive questions (e.g., top categories in that period, top sellers, delivery performance, payment mix).
- **Selective Time-Series Zoom & Pan**: Continuous pinch/wheel zoom and pan along the timeline for dense multi-month data, complete with a clean `↺ Reset Zoom` snap-back control.
- **Dynamic & Capability-Validated Follow-Up Engine**: Generates 2–3 fresh, non-repeating analytical next steps per turn, validated against active capabilities and session history.
- **Multi-Tier AI Resilience**: Seamless failover orchestration:
  $$\text{Tier 1 (NVIDIA NIM Nemotron)} \longrightarrow \text{Tier 2 (Groq Llama 3.3)} \longrightarrow \text{Tier 3 (Google Gemini)} \longrightarrow \text{Tier 4 (Offline Rule-Based AST Engine)}$$
- **Deterministic Chart Selection Engine**: Selects visualization types mathematically based on data shape, cardinality, and temporal continuity (never arbitrary).
- **Code Execution Sandbox**: Runs sandboxed Pearson/Spearman correlation tests, p-value calculations, and linear regressions for real statistical rigor.
- **Pinnable Multi-Card Dashboard**: Analysts can pin charts, export executive briefings in Markdown/PDF, and trigger live data refreshes with automated delta diff badges.
- **Enterprise Security & Performance**: Native sliding-window rate limiting (60 req/min), Content Security Policy (CSP), sub-second indexed SQLite geolocation lookups, and real-time SSE streaming.

---

## 🏛️ Architecture Overview

```mermaid
flowchart TD
    subgraph Client["Frontend Layer (Vanilla Web Standards)"]
        UI["Chat Interface (index.html / app.js)"]
        SSE["SSE Event Stream Reader"]
        CJS["Chart.js Dynamic Renderer"]
        Board["Pinnable Multi-Card Dashboard"]
    end

    subgraph Security["API Gateway & Security Middleware"]
        FastAPI["FastAPI Application (backend/main.py)"]
        RateLimit["Sliding Window Rate Limiter (60 req/min)"]
        CSP["Security Headers & Strict CSP"]
    end

    subgraph Routing["Query Intelligence & Orchestration"]
        Router["Agent Router (agent_router.py)"]
        Guard["CatalogGuard & Grain Validator"]
        LLMAgent["LLM Multi-Tier Agent (NVIDIA / Gemini / Nemotron)"]
        Fallback["Rule-Based Fallback Agent (Deterministic SQL)"]
    end

    subgraph Execution["Analytical Core & Sandbox"]
        MCP["Model Context Protocol (MCP) Tools Layer"]
        DB[(SQLite Olist E-Commerce DB)]
        Sandbox["In-Memory Statistical Sandbox (SciPy/NumPy)"]
        Diff["DiffEngine (Epsilon Delta & Rank Shifts)"]
        Synthesizer["Analytical Narrative Synthesizer"]
    end

    UI -->|Natural Language Query| FastAPI
    FastAPI --> RateLimit --> CSP --> Router
    Router --> Guard
    Guard -->|Valid Intent| LLMAgent
    Guard -->|Fallback Mode| Fallback
    LLMAgent -.->|API Failure / Timeout| Fallback

    LLMAgent -->|Tool Calls| MCP
    Fallback -->|Direct Queries| MCP
    MCP --> DB
    DB --> MCP

    MCP --> Sandbox
    Sandbox --> Synthesizer
    Synthesizer --> Diff
    Diff --> SSE
    SSE -->|SSE Tokens & Artifacts| UI
    UI --> CJS
    UI --> Board
```

---

## ⚡ Quick Start (One Command)

### Option A: Docker Compose (Recommended)

1. Clone the repository and configure environment keys:
   ```bash
   git clone https://github.com/your-org/ecommerce-analytics-chatbot.git
   cd ecommerce-analytics-chatbot
   cp .env.example .env
   ```
2. Launch the containerized application:
   ```bash
   docker compose up --build
   ```
3. Open **`http://localhost:8000`** in your browser.

### Option B: Local Python Environment

**Prerequisites:** Python 3.10+ installed.

1. Create and activate a virtual environment:
   ```bash
   python -m venv venv
   # On Windows:
   .\venv\Scripts\activate
   # On Linux/macOS:
   source venv/bin/activate
   ```
2. Install the package in editable mode:
   ```bash
   pip install -e .
   ```
3. Start the Uvicorn ASGI server:
   ```bash
   uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
   ```
4. Access the web interface at **`http://127.0.0.1:8000/`**.

### ⚙️ Configuration & Environment Reference

All settings can be placed in `.env` or exported as environment variables:

| Variable | Default Value | Description |
| :--- | :--- | :--- |
| `AGENT_MODE` | `llm` | Mode: `'llm'` for multi-tier AI failover, or `'fallback'` for **100% offline deterministic AST mode** (zero API keys required). |
| `NVIDIA_API_KEY` | *(empty)* | Tier 1 Primary LLM provider key (NVIDIA NIM). |
| `NVIDIA_MODEL` | `nvidia/llama-3.1-nemotron-70b-instruct` | Model identifier for NVIDIA NIM tier. |
| `GROQ_API_KEY` | *(empty)* | Tier 2 Ultra-fast failover provider key. |
| `GROQ_MODEL` | `llama-3.3-70b-versatile` | Model identifier for Groq tier. |
| `GEMINI_API_KEY` | *(empty)* | Tier 3 Primary failover provider key (Google Gemini). |
| `OPENROUTER_API_KEY` | *(empty)* | Tier 3 Alternative backup provider key. |
| `OPENROUTER_MODEL` | `nvidia/nemotron-3-super-120b-a12b:free` | Model identifier for OpenRouter tier. |
| `TIMEOUT_SECONDS` | `15` | Per-tier timeout threshold before automated failover triggering. |

> **💡 Zero-Cloud Offline Guarantee:** Set `AGENT_MODE=fallback` to run AXIOM completely disconnected from the internet. All natural language queries will be parsed by the deterministic AST SQL engine and validated against the local SQLite database.

---

## 🧪 5-Query Interactive Walkthrough

Test the conversational intelligence pipeline using these five representative scenarios:

```
+---------------------------------------------------------------------------------------------------+
|  #  | Query Prompt                                           | Chart Type          | Analytical Outcome                       |
+-----+--------------------------------------------------------+---------------------+------------------------------------------+
|  1  | "Show monthly revenue trend for 2017"                  | Line Chart          | Temporal trend, Q4 Black Friday surge    |
|  2  | "Which product categories generate the most revenue?"   | Horizontal Bar      | Ranked breakdown (bed_bath, health_beauty)|
|  3  | "Show monthly orders and average review score for 2017"| Dual-Axis Line      | Volume vs. satisfaction divergence       |
|  4  | "Do sellers with faster delivery get better reviews?"  | Scatter Plot + Fit  | Inverse delivery delay correlation (p<0.01)|
|  5  | "What was our marketing ad spend on Google Ads?"       | Catalog Refusal     | Clean refusal via CatalogGuard (OOD safe)|
+---------------------------------------------------------------------------------------------------+
```

### 1. Single-Metric Macro Trend
> **Prompt:** *"Show monthly revenue trend for 2017"*
- **Data Shape:** Chronological sequence $(t, \text{metric})$.
- **Visual Mapping:** **Line Chart** with fill gradient.
- **Insight:** Detects month-over-month trajectory, seasonal inflection points, and November revenue peak ($\text{R\$}~1.19\text{M}$).

### 2. Ranked Categorical Distribution
> **Prompt:** *"Which product categories generate the most revenue?"*
- **Data Shape:** Unordered high-cardinality discrete categories with scalar values.
- **Visual Mapping:** **Horizontal Bar Chart** (sorted descending).
- **Insight:** Eliminates truncated category names; reveals top sales drivers (`beleza_saude`, `cama_mesa_banho`, `relogios_presentes`).

### 3. Multi-Metric Divergence (Dual-Axis)
> **Prompt:** *"Show monthly orders and average review score together for 2017"*
- **Data Shape:** Parallel time-series with conflicting units ($\text{Count} \in [500, 7500]$ vs. $\text{Score} \in [1.0, 5.0]$).
- **Visual Mapping:** **Dual-Axis Line Chart** ($y_1$: Order Volume, $y_2$: Review Score).
- **Insight:** Highlights whether operational bottlenecks during peak holiday surges degraded customer satisfaction ratings.

### 4. Correlation & Hypothesis Testing
> **Prompt:** *"Do sellers with faster delivery get better reviews?"*
- **Data Shape:** Bi-variate continuous distribution across distinct seller IDs.
- **Visual Mapping:** **Scatter Plot** with linear regression trendline.
- **Sandbox Result:** Computes Spearman rank correlation:
  $$r_s = -0.384, \quad p < 0.001$$
  Confirms statistically significant negative correlation between delivery delay and review score.

### 5. Domain Boundary Guardrail
> **Prompt:** *"What was our marketing ad spend and customer CAC last quarter?"*
- **Data Shape:** Out-of-Domain (OOD) dimension absent from Olist transactional schema.
- **Engine Response:** `CatalogGuard` politely rejects without crashing:
  > *"Marketing spend, ad campaigns, CAC, and customer lifetime value are not tracked in the Olist e-commerce dataset. You can explore order volumes, category revenues, freight metrics, or delivery performance."*

---

## 🎨 Interactive Visualizations & Contextual Popovers

In AXIOM, charts are **not the end of an answer—they are an entry point for deeper investigation**.

```
                   [Chart Data Point Clicked]
                               │
            ┌──────────────────┴──────────────────┐
            ▼                                     ▼
   [Temporal Inflection]                [Categorical / Entity]
   e.g. Month: 2017-11                  e.g. State: SP
            │                                     │
   ┌────────┴────────┐                   ┌────────┴────────┐
   │ • Top Categories│                   │ • Top Categories│
   │ • Top Sellers   │                   │ • Top Sellers   │
   │ • Delivery Delays                   │ • Delivery Delays
   │ • Payment Mix   │                   └─────────────────┘
   └─────────────────┘
            │
            ▼
 [Dispatched directly through AXIOM's full analytical pipeline]
```

- **Contextual Popover Menus**: Clicking any bar, point, or slice opens an anchored, floating investigation menu dynamically tailored to that coordinate's semantic role (Month, State, Category, or Merchant).

```
┌──────────────────────────────────────────────────────────────┐
│  MONTHLY REVENUE TRENDS ACROSS 2017 & 2018      [↺ Reset Zoom] │
│                                                              │
│  R$ 1.2M ┤                   ╭──●  (Clicked: Nov 2017)       │
│  R$ 800k ┤             ╭─────╯  │                            │
│  R$ 400k ┤  ╭──────────╯        │ ┌────────────────────────┐ │
│          └──┴───────────────────┴─│ November 2017: R$1.19M │─│
│          Jan  Mar  May  Jul  Sep  │ ────────────────────── │ │
│                                   │ 🔍 Investigate:         │ │
│                                   │  → Top Categories       │ │
│                                   │  → Top Sellers          │ │
│                                   │  → Delivery Delays      │ │
│                                   │  → Payment Mix          │ │
│                                   └────────────────────────┘ │
└──────────────────────────────────────────────────────────────┘
```

- **Zero-Bypass Architecture**: Popover investigations are never client-side hacks; every selection dispatches a full natural language query through `CatalogGuard`, the AST sandbox, and the synthesizer.
- **Selective Time-Series Zoom & Pan**:
  - Automatically active on dense time series ($\ge 10$ monthly or daily points).
  - Scroll with the mouse wheel or trackpad pinch to zoom into quarterly or monthly micro-trends; drag along the X-axis to pan.
  - A clean `↺ Reset Zoom` button appears dynamically in the header once zoomed to snap back instantly.
  - Disabled for categorical rankings (e.g. Top 5 Categories) to maintain clean layout boundaries.

---

## 🧭 Dynamic & Validated Follow-Up Engine

AXIOM avoids the repetitive canned questions common in chatbots by deploying a dedicated follow-up generator:

1. **Deterministic Capability Validation**: Every candidate follow-up passes through `CatalogGuard` and our 6-domain capability matrix. Questions referencing uncomputable concepts (customer churn, CAC, marketing ad spend, profit margins) are rejected before reaching the user.
2. **Semantic Deduplication**: Questions are fingerprinted by `(Entity, Metric)` tuples to prevent duplicate angles (e.g., asking about category sales after category revenue).
3. **Cross-Angle Diversification**: Every turn offers 2–3 distinct analytical directions:
   - **Driver Breakdown**: e.g., *"Which categories contributed most to that change?"*
   - **Entity Trace**: e.g., *"Which sellers drove the highest volume or revenue?"*
   - **Operational Impact**: e.g., *"How did delivery performance change?"*
4. **Calm Analytical Voice**: Eliminates marketing buzzwords (*"rockstar merchants"*, *"dive deeper"*, *"unlock insights"*), ensuring every suggestion sounds like a senior business analyst.

---

## 📊 Deterministic Chart Selection Engine

The system does not leave data visualization to random model generation. Chart selections follow strict mathematical guidelines:

```
                                  [Query Result Data]
                                           |
                    +----------------------+----------------------+
                    |                                             |
             [Temporal Axis?]                              [Categorical / Entity?]
                    |                                             |
          +---------+---------+                         +---------+---------+
          |                   |                         |                   |
    [Single Metric]     [Dual Metrics]            [Continuous (X, Y)]   [Ranked Top-N]
          |                   |                         |                   |
     Line Chart         Dual-Axis Line             Scatter Plot       Horizontal Bar
```

| Data Cardinality & Type | Chart Type | Decision Rationale |
| :--- | :--- | :--- |
| **Chronological Time Series (1 Metric)** | **Line Chart** | Preserves temporal velocity, trend direction, and seasonal continuity. |
| **Chronological Time Series (2 Metrics)** | **Dual-Axis Line Chart** | Decouples incompatible units (e.g., volume vs. percentage or star rating). |
| **Discrete Categorical Rankings (Top N)** | **Horizontal Bar Chart** | Accommodates long category strings cleanly without label truncation. |
| **Part-to-Whole Composition ($\le 6$ slices)** | **Donut Chart** | Highlights share distributions (e.g., payment type breakdown: credit card vs. boleto). |
| **Bivariate Entity Correlation ($N \ge 15$)** | **Scatter Plot** | Reveals clusters, outliers, and linear trends across independent sellers or products. |
| **Review Rating Granularity ($1\dots 5$)** | **Stacked / Distribution Bar** | Displays sentiment distribution across rating tiers. |

---

## 🤖 LLM Multi-Tier Failover & Fallback Architecture

To ensure uninterrupted uptime during API rate limits or network outages, AXIOM implements a multi-tier fallback architecture:

```
[User Request] 
      │
      ▼
┌──────────────────────────────────────┐
│ Tier 1: NVIDIA NIM                   │
│ nvidia/llama-3.1-nemotron-70b        │  ──(Success)──► [Structured Response]
└──────────────────────────────────────┘
      │ (Timeout / API Error / Circuit Breaker)
      ▼
┌──────────────────────────────────────┐
│ Tier 2: Groq                         │
│ llama-3.3-70b-versatile              │  ──(Success)──► [Structured Response]
└──────────────────────────────────────┘
      │ (Quota Limit / API Error)
      ▼
┌──────────────────────────────────────┐
│ Tier 3: Google Gemini / OpenRouter   │
│ gemini-2.0-flash / nemotron-3        │  ──(Success)──► [Structured Response]
└──────────────────────────────────────┘
      │ (Network Unavailable / Local Mode)
      ▼
┌──────────────────────────────────────┐
│ Tier 4: Offline Fallback Agent       │
│ Deterministic AST SQL Engine         │  ──(Success)──► [Guaranteed Chart]
└──────────────────────────────────────┘
```

- **Unified Interface:** Every tier implements the strict `ILLMAgent` contract and returns an `AgentResponse` containing `status`, `insight`, `data`, and `chart_config`.
- **Zero-Cloud Offline Mode:** Setting `AGENT_MODE=fallback` disables all external API calls and runs entirely on deterministic local logic.

---

## 🛡️ Semantic Ontology & CatalogGuard

AXIOM guards against hallucinated columns, tables, and metrics:

1. **Whitelisted Table Schemas:** Enforces strict column validation over `orders`, `order_items`, `order_payments`, `order_reviews`, `products`, `sellers`, `customers`, and `geolocation`.
2. **Grain-Aware Join Rules:** Pre-validates joins between 1:N and M:N tables (e.g., `orders` $\to$ `order_items`) to avoid accidental Cartesian products and duplicate revenue aggregations.
3. **Automated Portuguese $\to$ English Mapping:** Transparently joins `product_category_name_translation` so international business users see standardized category labels.
4. **Representative Geolocation Resolution:** Pre-computes zip-code centroids to prevent fan-out when joining spatial customer or seller coordinates.

---

## 📌 Pinnable Executive Dashboard & DiffEngine

AXIOM includes an interactive multi-card dashboard drawer allowing analysts to track recurring metrics and detect shifts over time.

### Automated Delta Diff Engine (`DiffEngine`)
When an analyst clicks **Refresh All** or refreshes a pinned card:
1. The underlying parameter query re-executes against the database.
2. The `DiffEngine` computes epsilon-protected relative variance:
   $$\Delta_{\text{rel}} = \frac{v_{\text{new}} - v_{\text{old}}}{v_{\text{old}} + \varepsilon}$$
3. **Change Detection Badges:**
   - **Gainers / Losers:** Flags entities with $|\Delta_{\text{rel}}| \ge 5\%$.
   - **Rank Inversion:** Tracks additions or drops in the Top-5 set using Jaccard similarity ($J < 0.85$).
4. Pinned cards, layouts, and filters persist across browser sessions in SQLite (`data/dashboard.db`).

---

## 🔬 Automated Verification & DOM Testing

AXIOM includes a comprehensive testing suite combining headless API tests and real-user browser DOM simulations:

### 1. Backend Contract & Logic Tests
```bash
# Run complete test suite (47/47 passing)
pytest tests/ -v
```

### 2. End-to-End Headless DOM Simulation
AXIOM is verified using automated browser subagent sessions (`Playwright` DOM driver):
- **DOM Selector Verification:** Verified `<textarea id="query-input">`, `<button id="send-btn">`, and `.topbar-action-btn`.
- **Canvas Rendering:** Confirmed responsive Chart.js rendering within dynamic `<div class="chart-wrapper">` elements.
- **Table View Toggle:** Validated table expansion displaying rows, currency formatting (`R$`), and raw data downloads.
- **Executive Export:** Tested Markdown briefing generation from the pinned drawer.

---

## 📡 REST & Server-Sent Events (SSE) API Reference

### 1. SSE Conversational Stream
```http
POST /api/chat/stream
Content-Type: application/json
```
**Request Body:**
```json
{
  "query": "Show revenue per payment type",
  "session_id": "session-xyz-123",
  "context": {}
}
```
**Event Stream Output:**
```
event: thinking
data: {"stage": "Formulating execution plan..."}

event: token_start
data: {}

event: token
data: {"token": "Credit"}

event: token
data: {"token": " cards account for 78.3% of total volume..."}

event: artifact
data: {
  "status": "SUCCESS",
  "chart_config": { "type": "doughnut", "data": { ... } },
  "data": [ ... ],
  "insight": "..."
}

event: done
data: {}
```

### 2. Standard Chat Query
```http
POST /api/chat/query
```
Returns a synchronous JSON payload containing `insight`, `data`, and `chart_config`.

### 3. Pinned Dashboard Endpoints
- `GET /api/dashboard/charts` — Retrieve all pinned charts for the current session.
- `POST /api/dashboard/charts` — Pin a new chart card to the persistent board.
- `POST /api/dashboard/charts/{id}/refresh` — Re-execute chart query and compute delta diff.
- `DELETE /api/dashboard/charts/{id}` — Unpin and delete card.
- `POST /api/dashboard/briefing` — Generate an executive Markdown report of all pinned cards.

---

## 📂 Project Directory Layout

```
.
├── backend/
│   ├── main.py                   # FastAPI server, rate limiter, CSP middleware
│   ├── agents/                   # AgentRouter, LLMAgent (NVIDIA/Gemini/OpenRouter), FallbackAgent
│   ├── analytics/                # ChartSelector, ChartBuilder, Sandbox, Synthesizer, DiffEngine
│   ├── api/routes/               # REST & SSE endpoints (/api/chat, /api/dashboard)
│   ├── core/                     # SessionStore, Configuration, System Settings
│   ├── dashboard/                # Pinned dashboard manager, Briefing generator, DiffEngine
│   ├── db/                       # SQLite connection pool & query executor
│   ├── mcp/                      # Model Context Protocol (MCP) tool implementations
│   │   └── tools/                # orders, products, sellers, reviews, payments, delivery
│   ├── models/                   # Pydantic schema contracts & request/response models
│   └── semantic/                 # Business ontology, CatalogGuard, query IR planner
├── frontend/
│   ├── index.html                # Responsive single-page analytical workbench
│   ├── app.js                    # SSE stream consumer, Chart.js lifecycle, dashboard drawer
│   └── style.css                 # Custom design tokens, glassmorphism, responsive grid
├── data/                         # SQLite databases (olist.db, dashboard.db)
├── tests/                        # Pytest suite (contract, tool, and integration tests)
├── Dockerfile                    # Containerization build specification
├── docker-compose.yml            # Multi-service container orchestration
├── pyproject.toml                # Package configuration & dependencies
└── README.md                     # Comprehensive platform documentation
```

---

## 📄 License & Credits

- Built for e-commerce business analytics over the [Kaggle Olist Brazilian E-Commerce Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce).
- Released under the [MIT License](LICENSE).
