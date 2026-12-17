# Project Chronicle — AXIOM

> **Last updated:** 2026-12-17 · **Status:** IN-PROGRESS · **Headline result:** backend rebuilt; UI rebuilt in the owner-chosen "Glacier" design (third design; first two rejected) with 3D ice-crystal, motion layer and collapsible sidebar and the owner-chosen "Prism" logo; pre-demo check done (S-2026-12-11i); audit pass 4 + motion/3D upgrade (S-2026-12-17a, uncommitted); 177/177 tests pass
> **Full history:** [`docs/chronicle_archive/`](chronicle_archive/)

**How to read this file.** Sections 0–2 tell you where things stand. Sections 3–7 describe the system, inputs, outputs and results. Sections 8–11 are lessons. Section 13 is the session log.

---

## 0. Briefing (read this first)
- **Task:** AXIOM is a chat-style analytics assistant that answers plain-English business questions over the public Olist Brazilian e-commerce dataset (2016–2018), returning a narrative, a chart and the underlying table.
- **Where we are:** repo cloned from `github.com/gautamhardik/AXIOM` (`master` @ `37f0126`). Audit pass 1 found many correctness, security and packaging defects (§11). The backend was rebuilt (§3) and a new frontend written on local branch `overhaul`. Audit pass 2 (security + correctness) findings are fixed (§11). Committed locally as `f2d56f3` on `overhaul` (145 files, +11,410 / −16,293); not pushed.
- **What the system is:** FastAPI backend over SQLite built from the Olist CSVs plus two derived fact tables; 12 parameterised analytics tools (also served over MCP); a deterministic question parser; optional LLM tier (any OpenAI-compatible provider) used only to plan unmapped questions and to write narratives that pass a number-grounding check; static frontend. All code is the project's own; libraries: FastAPI, Uvicorn, Pydantic, httpx, MCP SDK, Chart.js 4, three.js 0.170, Outfit / Geist Mono fonts (OFL), all self-hosted.
- **Main strategic fact:** the original test suite passed 47/47 while the app answered many questions wrongly (filters ignored, wrong units, wrong sort). Passing tests here did not mean correct answers; the query battery in §7 is the real check.
- **Next decision:** none open on merging: `overhaul` merged into `master` via PR #1 (`6b778fa`, S-2026-12-17m). Live at https://axiom-seven-lovat.vercel.app.
- **Rules you must not break:** §8 rows 1–3 (revenue definition, no LLM-written SQL, no fabricated numbers).

## 1. Project Overview
| Item | Value |
| :--- | :--- |
| Goal | Correct, production-grade analytics chatbot with a polished chat UI |
| Users | Analysts / reviewers exploring the Olist dataset; portfolio project of the owner |
| Success metric | Every battery question in §7 answered with correct numbers, honoured filters, correct chart type; tests + lint green; no P0/P1 audit findings open |
| Constraints | Runs offline with no API keys (`AGENT_MODE=fallback`); SQLite only; no heavy frameworks |

## 2. Current State & Next Steps
**Live:** https://axiom-seven-lovat.vercel.app (Vercel, S-2026-12-17i). **Pending:** owner review of the Glacier build (S-2026-12-11f). Designs 1 ("instrument panel") and 2 ("Atlas") were rejected by the owner, see §9. Design picked by the owner from rendered mockups: light green, then refined toward "glacier / marble / clear water".

**Prioritised queue:**
1. ~~[P0] Packaging, data bootstrap, wrong numbers, ignored filters~~ — done (R2).
2. ~~[P0] Security: XSS, inline handlers, CORS, unscoped deletes~~ — done (R2/R3).
3. ~~[P1] LLM tier rewrite~~ — done; narration is buffered and number-checked before display (R3).
4. ~~[P1] New chat UI~~ — built and checked in the browser pane: dark + light themes, Chart / Table / SQL tabs, pin + board, command palette, mobile 375 px (sidebar drawer, no overflow after fix).
5. ~~[P1] Audit pass 3~~ — done: frontend review (no XSS) and backend review (~250 questions vs raw SQL; every number it compared matched; parsing/intent defects fixed, see §11). Optional next: a fourth independent pass.
6. ~~[P1] UI redesign after two owner rejections~~ — done (S-2026-12-11f): Glacier design chosen from 6 + 4 + 6 + 3 rendered mockups; built and checked in the browser pane (desktop, 375 px phone, light and dark, board, command menu).
7. ~~[P2] Truthful README, `.gitignore`~~ — done. `.ai/` kept for now: it holds the original frozen spec, which conflicts with the rebuild (§11 "Spec conflict"); owner decides.

**Committed (S-2026-12-17l, `0ceff63`):** previously uncommitted work — S-2026-12-17a (audit pass 4 fixes), 17b (brand in top bar), 17d (year ring, decorative motion removed) (17f order-flow background built, then reverted in 17g). Awaiting owner review, then commit.

**Open decisions for the user:** (1) push / PR of branch `overhaul` (committed locally, `f2d56f3`); (2) the original frozen spec in `.ai/` (exactly six MCP tools, web app calling tools through an MCP stdio client) vs the rebuild (12 tools called in-process; MCP server exposes all 12) — keep, or align; (3) license: the old README claimed MIT but no `LICENSE` file exists.

## 3. Methodology — How the System Works Now
| Stage | What it does | File |
| :--- | :--- | :--- |
(Rebuilt 2026-12-11; the old agents/analytics/semantic packages were removed.)

| Stage | What it does | File |
| :--- | :--- | :--- |
| Loader | CSV → raw tables (empty cells → NULL) → `fact_orders` (1 row/order: revenue, freight, payments, avg review, delivery days, is_late) and `fact_items` (1 row/item with English category, seller state) | `backend/db/loader.py`, `facts.sql`, `setup.py` |
| Metrics engine | whitelisted metric × group SQL over the fact tables; item filters scope item measures; bound parameters only | `backend/tools/metrics.py` |
| Tools (12) | trends, category / seller / state rankings, delivery, reviews (incl. 1–5 distribution), payments, retention, relationship (Pearson/Spearman + p), compare_periods (any two periods, drivers by category/state), order status (cancellations), metadata. Filters: dates, customer state or several states (regions), seller state, categories | `backend/tools/analytics.py`, `registry.py` |
| Parser | question → slots (metric, dimension, dates incl. "last month/quarter", states, IBGE regions, categories, limit, polarity, min orders, two-period comparisons) → plan; follow-up merging ("by orders", "within 60 days", "show the slowest 5") | `backend/engine/parser.py`, `vocab.py` |
| Presenter | narrative, KPI tiles, chart spec, table — all computed from rows | `backend/engine/present.py` |
| Pipeline | parse → [LLM plan if unmapped] → tool → present → [LLM narrative, rejected if any number is ungrounded] → suggestions → save turn | `backend/engine/pipeline.py` |
| LLM client | OpenAI-compatible, ordered failover, 60 s cooldown per failing provider | `backend/llm/` |
| API | `/api/chat/stream` (SSE: stage, result, delta, done, error; LLM text is buffered and checked before any delta is sent), `/api/chat/query`, `/api/pins`, `/api/health`, `/api/info` | `backend/api/`, `backend/main.py` |
| MCP server | same tools over stdio | `backend/mcp/server.py` |
| Frontend | static SPA, vanilla ES modules, strict CSP (no inline script). Design "Glacier" (S-2026-12-11f): full-window WebGL background (`assets/js/bg.js`: domain-warped "clear-water" light lines, faint marble veins, icy teal wash; drawn at half resolution, ~30 fps, paused in background tabs, single still frame under reduced motion); frosted white panels; Outfit for all text, Geist Mono for SQL; light theme (icy) and dark theme (deep teal "glacier night"); start screen = centred headline, the one composer (moved into the start screen, docked at the bottom during a chat), 4 suggestion cards with real monthly sparklines from `/api/info` `trends`; chat = gradient user bubble, assistant avatar, KPI cards, Chart / Table / SQL pill tabs; board drawer; command menu. Start-screen 3D (S-2026-12-17d, replaced the decorative ice crystal of S-2026-12-11g/17a): `assets/js/ring.js` "year ring", 20 bars around a ring, one per month Jan 2017 to Aug 2018, height = delivered orders (from `/api/info` `trends.orders`); months rise in time order on open; typing a question or pointing at an example card lights the months it covers (years, month names, quarters, Black Friday; parsed in the browser for the preview only) and turns them to the front with their total; pointing at a bar shows its month; frames are drawn only while something moves; caption and `aria-label` state what it shows. Decorative motion removed in the same session (card and KPI tilt, light spots, headline word reveal, placeholder typing, send-arrow flight, turning composer border, sidebar sheens, background speed-up, table-row stagger). Kept: motion that reports state (answer progress ring and shimmer, chart bars arriving, tab highlight moving, composer moving between start screen and dock, theme reveal, toasts). Brand lockup in the top bar (S-2026-12-17b). Collapsible sidebar (S-2026-12-11h): desktop toggle button and Ctrl/Cmd+B fold it to a 72 px icon rail (animated grid column, choice kept in `localStorage["axiom.sidebar"]`), tooltips from one body-level `.rail-tip` element, clicking the rail search icon expands and focuses search; phones (<=960 px) keep the slide-in drawer. Logo "Prism" (owner pick of 6): six-facet ice crystal seen from above; inline in the top-bar brand lockup (S-2026-12-17b), `i-logo` symbol on a deep-teal tile for the answer avatar and `assets/img/mark.svg` favicon (`?v=4`); wordmark stays Outfit | `frontend/index.html`, `frontend/assets/{css,js,vendor,fonts,img}` |

## 4. Inputs
| Input | Location | Size | Notes |
| :--- | :--- | :--- | :--- |
| Olist Brazilian E-Commerce (Kaggle `olistbr/brazilian-ecommerce`, CC BY-NC-SA 4.0) | `data/raw/*.csv` (gitignored) | 9 CSVs, 42.6 MB zip | Downloaded 2026-12-11 with Kaggle CLI. The URL in `config.py` (`raw.githubusercontent.com/olist/...`) returns 404. |
| SQLite DB | `data/olist.db` (gitignored) | 193 MB | Built by `python -m backend.db.loader`; row counts verified: orders 99,441; order_items 112,650; order_reviews 99,224; products 32,951 |

## 5. Outputs & Artifacts
| Artifact | Location | Status |
| :--- | :--- | :--- |
| Branch `overhaul` | local clone | in progress, not committed or pushed |
| Dev preview | local launch config in the parent folder (outside the repo) runs uvicorn on port 8765 | local only |

## 6. Results Ledger
| ID | Date | What changed | Result | Verdict |
| :--- | :--- | :--- | :--- | :--- |
| R0 | 2026-12-11 | Baseline `master@37f0126`, deps as declared | pytest 38 pass / 9 fail (pytest-asyncio, sqlglot missing) | packaging broken |
| R1 | 2026-12-11 | Baseline + sqlglot, numpy, pandas, pytest-asyncio installed | pytest 47/47 pass; query battery: ≥10 of 23 answers wrong (see §11) | tests do not cover correctness |
| R2 | 2026-12-11 | Backend rebuild (fact tables, tools, parser, presenter, LLM tier, API) | `pytest -q tests` → 91 passed (25 tool, 41 parser, 12 API, 6 LLM-mock, 7 real-data) | correct on battery; audit pass 2 pending |
| R3 | 2026-12-11 | Audit pass 2b (security) fixes: pin plan validation, 64 KB body limit, MCP on low-level server with real schemas, NaN-safe JSON, query concurrency cap + 15 s deadline, provider cooldown only on 429/5xx, buffered narration | 91 passed (before new tests) | no P0 security findings open |
| R5 | 2026-12-11 | Audit pass 3 fixes (frontend + backend), see §11 "Audit pass 3" | `pytest -q tests` → 169 passed; ruff check + format clean; reviewer's failing questions re-run on real data (scratch battery) — all P0/P1 items answer correctly | backend reviewer: ~150 of ~250 distinct questions fully correct before fixes; numbers always matched raw SQL |
| R6 | 2026-12-11 | UI redesign "Atlas" (fonts, palette, layout, map hero) + map builder + 2 tests | `pytest -q tests` → 171 passed; ruff check clean; `node --check` on all JS; chart palette run through a colour-vision validator script (light: all gates pass, contrast warning on orange/yellow, covered by the table view; dark: all pass); browser pane screenshots at 1440×900 and 375×812, both themes | owner review pending |
| R7 | 2026-12-11 | Glacier UI build: new CSS, `bg.js` shader background, Outfit font, composer move, sparkline cards, `/api/info` `trends` (Jan 2017 to Aug 2018 monthly revenue / orders / late rate / avg review); Atlas map files removed | `pytest -q tests` → 169 passed (171 minus the 2 removed map tests); ruff clean; `node --check` all JS; trends revenue sum R$ 13,181,027.13 = the app's own Jan 2017 to Aug 2018 answer; chart palette validated (light #00939a… all gates pass, contrast warning on orange/yellow covered by table view; dark all pass); browser pane checks desktop + 375 px, light + dark | owner review pending |
| R16 | 2026-12-17 | Slim gzip runtime DB for Vercel cold start | unpack 6.4 s → 1.1 s (Vercel logs); answers identical on 18-question battery | live |
| R15 | 2026-12-17 | App store moved to Neon Postgres on Vercel | follow-up kept context across requests; pins persisted in Neon; store tests 10/10 on SQLite + Neon | live |
| R14 | 2026-12-17 | Vercel deployment of the app (compressed DB unpacked to /tmp) | https://axiom-seven-lovat.vercel.app: health ok, 2017 revenue R$ 5,962,902.01 matches local | live |
| R13 | 2026-12-17 | Launch video v2 from owner recording (Remotion edit + synthesised music) | `../AXIOM Launch Video.mp4`: 1080p60, 73.81 s, −16.3 LUFS, no freezes ≥0.5 s | owner review pending |
| R11 | 2026-12-12 | Demo recording (GIF) via the Chrome extension recorder | `~/Downloads/axiom-demo.gif`: 13,575,771 bytes, GIF89a, 46 frames, 1440×731; export options: watermark, action labels, progress bar, click indicators all off; first frame checked (clean) | owner review pending |
| R10 | 2026-12-11 | Pre-demo check: cold start, 44-question API battery + follow-ups + stream + pins, scripted click-through of every UI feature, 375 px, dark, logs, console | Cold start: server up <1 s, first `/api/info` 1.9 s then 0.2 s (curl, port 8000). Battery: 0 failures, 0 non-200 except empty question → 422 (expected). Server time before cache: greetings 2 ms, time series ~0.5 s, category/seller rankings 2.2–4.8 s; after cache + warm-up (14.4 s in background, log line `Warm-up done`) starter questions 0.01–0.14 s. Browser: new chat, starter, tabs, PNG/CSV/Markdown downloads, copy SQL/answer, pin, board open/refresh (both pins re-run)/close, suggestion chip, ask again, command menu, search, delete chat, theme, sidebar collapse, stop mid-answer then ask again, `/` focus, empty-send guard, char counter, reload restores chats; server logs: no errors; `.venv` pytest 172 passed | committed `38c8d34` (local) |
| R9 | 2026-12-11 | Collapsible sidebar + six logo options and a brand-system board | `.venv` pytest → 170 passed; ruff clean; `node --check` all JS; browser pane: collapse → 72 px, no overflowing items, tooltip shows, Ctrl+B toggles, state survives reload, rail search click expands and focuses, dark mode, 375 px drawer 300 px with labels and no overflow; boards rendered to `../AXIOM-design-options/brand/logos-1.png`, `logos-2.png`, `brand-system.png` | owner picked logo 2 "Prism"; applied (sidebar, avatar, favicon checked in browser pane and headless at 128/32/16 px) |
| R8 | 2026-12-11 | Motion + 3D crystal; `/api/info` summary cached per database file with a partial response if the first query hits the deadline (was a 500 under load); focus no longer scrolls the start screen; stale delayed scroll guarded; restored KPIs skip count-up | `.venv` pytest → 170 passed (new `test_info_is_cached_and_survives_a_slow_first_query`); ruff clean; `node --check` all JS; browser pane: question from start screen moves composer to dock, no console errors, KPIs final values, 375 px no overflow; headless 1440×900 screenshots of crystal in both themes | owner review pending |
| R12 | 2026-12-17 | Audit pass 4 (backend + frontend reviews) fixes; crystal v2; motion and UX upgrades | `.venv` pytest → 177 passed; ruff clean; `node --check` all JS; headless Chrome 1440×900 both themes + 375×812: 0 page errors, no overflow | owner review pending; not committed |
| R4 | 2026-12-11 | Audit pass 2a (correctness) fixes: see §11 "Audit pass 2" | `pytest -q tests` → 127 passed; ruff check + format clean; 45-question real-data battery checked by hand (scratch script, not in repo) | all listed 2a items answer correctly |

## 7. Evaluation — What to Trust
- Old suite (47 tests) removed: it passed while answers were wrong.
- New suite `tests/`: synthetic dataset with hand-computed expectations covering fan-out traps (`conftest.py` `EXPECTED`); parser cases from the original assignment questions; API/security; mocked LLM; `realdata` tests compare tools with independent SQL on raw tables (skipped when `data/olist.db` is absent, e.g. in CI).
- Verified real figures (source: `tests/test_realdata.py` + tool runs 2026-12-11): delivered orders 96,478; revenue R$ 13,221,498.11; payments R$ 15,422,461.77; per-order avg review 4.156; customers 93,358; Dec 2017 revenue R$ 726,033.19; seller-level delivery days vs avg review Spearman ρ −0.46 (n = 804 sellers with ≥ 20 orders, p < 0.001) — the README's ρ = −0.384 was not reproduced.

## 8. Rules & Invariants
| # | Rule | Why |
| :--- | :--- | :--- |
| 1 | Revenue = `SUM(order_items.price)` for `order_status='delivered'`; freight excluded | project definition (`.ai/DO_NOT_CHANGE.md` #7) |
| 2 | The LLM never writes SQL; it only picks tools/parameters | security, from original invariants #15 |
| 3 | No hard-coded or invented numbers in answers | baseline `llm_agent.py` shipped a made-up 2019 forecast (R$ 18.5M–19.2M) |
| 4 | App must work with zero API keys | offline mode is a core feature |
| 5 | Every tool queries `fact_orders` / `fact_items`; measures are pre-aggregated per order or per (order, group) | prevents join fan-out (old code overcounted payments by 28% via the semantic engine) |
| 6 | `to_date` is inclusive (compare on `purchase_date`) | old tools dropped the last day (≈1.3% of December 2017) |
| 7 | An LLM narrative is shown only if every number in it appears in the computed results; it is buffered and checked before any text reaches the client | `backend/llm/prompts.py:ungrounded_numbers`, `backend/engine/pipeline.py` |
| 8 | Ranking shares use the whole filtered selection as denominator (before HAVING / LIMIT) | audit 2a: `min_orders` inflated shares |
| 9 | Comparisons that touch the partial last year/quarter are cut to the same months in both periods | 2018 data ends 29 Aug 2018; "2017 vs 2018" otherwise compares 12 vs 8 months |

## 9. Dead Ends (negative knowledge)
| Approach | Result | Root cause | Rule |
| :--- | :--- | :--- | :--- |
| Bootstrap via `DATASET_URL` | 404 | Olist never published that zip on GitHub | use Kaggle CLI or a local CSV folder |
| sqlglot "semantic SQL sandbox" over raw tables | filters crashed, time grouping rejected by its own whitelist, payments overcounted 28% | generic SQL compilation over raw multi-grain tables is fragile | whitelisted metric fragments over pre-aggregated fact tables |
| First UI design (near-black + amber/teal accents, Geist + Instrument Serif, mono labels, aurora gradient + grain, globe with arcs, card grid) | rejected by the owner: typography, colours and background all disliked | it followed common template defaults (dark + single bright accent, mono data labels, uppercase eyebrows, gradient washes, identical rounded cards) and nothing in it came from the subject | derive the look from the subject (here: the dataset's own map of Brazil); one decorative element; no uppercase labels, middle-dot meta strings or mono labels |
| Second UI design "Atlas" (cool paper, Newsreader serif + Schibsted Grotesk, dot map of Brazil from the orders, editorial layout) | rejected by the owner: did not look like a modern, impressive product | "plain and elegant" was read as editorial minimalism; the owner wanted a polished SaaS look with a strong background | show rendered options (images) before building; the owner judges by background, colour and type first |
| "Order flow" background (real seller->customer routes as moving dots over Brazil, S-2026-12-17e/f) | built in Glacier, then reverted by the owner the same day | not recorded; owner chose "revert" without a reason [UNVERIFIED cause] | keep option videos for reference; ask what did not work before the next background attempt |
| Keyword `if/elif` router + 4 parallel pipelines | many questions silently dropped filters | no single representation of the question | one parser producing slots → one plan |

## 10. Lessons (strategic)
- Self-reported scores in the old `.ai/` notes ("9.3/10", "RELEASE VERIFIED") were not backed by results; treat them as unverified.

## 11. Known Issues & Uncertainties (audit pass 1, 2026-12-11)
Backend (verified with the query battery or scratch scripts):
- Undeclared deps: `sqlglot`, `pandas`, `numpy`, `httpx`; dev deps `pytest-asyncio`. Docker image would crash the semantic engine.
- `DATASET_SHA256` empty → `bootstrap.py` always raises; URL is 404; `geolocation_centroids` never populated.
- Filters dropped: "top 5 categories in RJ" ignores RJ; "review distribution for electronics" ignores the category; "average freight by state" answers with on-time rates; "average order value" returns order counts; "how many customers" refused.
- Wrong numbers / labels: category narrative prints volume as "R$ 9,272.00 in revenue"; growth % computed from a 1-order base month (+1,264,277%); root-cause text says "Orders +0.0%" (reads `total_orders`, tool returns `orders`); "faster delivery" sorted slowest-first (189.9 days called "fastest").
- Ranked categories / sellers drawn as `dual_axis_line`.
- `synthesizer.py` uses `asyncio` without importing it (no-LLM streaming path).
- `llm_agent.py`: fabricated forecast text; a 4.5 s outer timeout makes tiers 2–4 unreachable; LLM used only if OpenRouter/Gemini keys set (NVIDIA/Groq-only setups ignored); system prompt tells the model to answer any off-topic question; model id `gemini-3.6-flash` hard-coded.
- Dashboard: global (no session scoping), `DELETE /charts` wipes all; drops (−50%) never flagged; refresh with empty result nulls stored data; dedup by title loses charts; errors returned as HTTP 200.
- Session store: duplicate `turn_index` under concurrency; unbounded growth.
- CORS `*` with credentials; CSP needs `unsafe-inline`.
- Dead code: `anomaly_detector.py`, `hypothesis_analyzer.py`, `forecast_engine.py`, `core/health.py`, `models/evidence.py`.
- Old product name "PISTA" in user-facing text.
Frontend:
- XSS: `marked` output inserted unsanitised; inline `onclick` strings injectable via backslash.
- SSE `error` event ignored → silent re-POST to `/query`; no abort/stop; double submit possible.
- Chart instances leak; CDN scripts unpinned/no SRI; no a11y labels, no focus styles, no reduced-motion.
Docs:
- README claims not backed by the code: Spearman r = −0.384 example, "47/47 passing", PDF/Markdown export, Playwright DOM tests. `.ai/BASELINE.md` lists synthetic numbers (e.g. "100 sampled sellers").
- Git history has commits authored as "AI Engineer <engineer@ecom-analytics.local>" (owner's rule: no AI attribution). Rewriting history needs a force push — owner's decision.

### Audit pass 3 — backend (2026-12-11, independent reviewer, ~250 questions checked against its own SQL on raw tables)
No arithmetic defect found: every number it compared matched. Fixed (tests in `tests/test_parser.py` "Third audit" cases, `test_tools.py`):
- P0: two-period comparisons of averages (`by=none`) answered "No delivered orders" — empty-rows check now looks at period totals. "Still shipped" / "orders by status" routed to `get_order_status`. Exclusions ("excluding SP", "outside São Paulo", "other than SP and RJ", "excluding health_beauty") filtered *to* the entity — now inverted correctly (`states` = all others; new `exclude_categories` filter).
- Dates: "since / after / before / up to <period>", "January through March 2017", single days ("24 Nov 2017"), Black Friday, invalid dates (note, no filter), years in words ("twenty seventeen"). `_filters` now passes open-ended bounds.
- States: lower-case lists ("sp, rj and mg"); seller vs customer roles ("sellers in RJ delivered to customers in SP" → seller_state=RJ, state=SP); "from seller" no longer read as SE.
- Metrics/intents: star-count questions → distribution with the asked star level first; review of late vs on-time orders (new `delivery_status` grouping: late 2.27 vs on time 4.29, real data); satisfaction rankings by state (positive share); "bought more than once" → retention; "share of revenue from SP" → ranking with the focus entity's share first (SP 38.3%); top-N share bullet; dataset counts → metadata (+ products); new metrics `items_per_order`, `orders_per_customer`, `review_rate`; customer-level rankings refused with an explanation; medians noted as not computed; boleto share of orders (18.9% of 2018 delivered orders) as well as of value; average installments (3.50); "concentrated" no longer read as "rated"; GMV for "including freight"; definitions ("how is revenue calculated?") answered with the definition; write requests ("delete all orders", "DROP TABLE") refused.
- Thresholds: `min_value` / `max_value` on rankings ("average review above 4.5", "revenue above 100k", "fewer than 1000 orders"); decimals kept by the normaliser; list limit raised to 100 for "which … have more than N".
- Top-N: "which 3 states …"; "most 1-star" no longer parsed as limit 1.
- Comparisons: group-ranking questions ("which categories declined most in 2018", "biggest drop … from 2017 to 2018") use the named years, lead with the groups that actually fell/rose, and skip the "did not drop" premise line; contribution text reworded ("<1% of the net rise, against the trend").
- Chart requests ("as a bar chart", "make it a bar chart", pie → doughnut) honoured or noted; month-over-month growth adds a change column and sentence.
- Follow-ups with "their/them/they" keep context; unknown places/categories get a note; order status by customer state or month (canceled share, min 30 orders per state); region rollup ("revenue by region"); state rankings of rate metrics need ≥ 30 orders; "most late deliveries" ranks by late-order count.
- Wording: plurals, "-0%", dataset spellings ("Fashio", "Costruction", "confort") shown corrected; shares labelled "in this selection" when filtered; long sparse-period notes shortened.
Still open (P2): a question naming the same state for seller and customer ("from sellers in SP to customers in SP") keeps one role; "top 0" / "top -3" / typos like "fivee" fall back to defaults silently; installments by state not supported (answered overall).

### Audit pass 3 — frontend (2026-12-11, independent code review; no XSS path found)
Fixed and checked in the browser pane:
- Stored history was trusted blindly: malformed localStorage broke boot. `store.js` now validates every conversation, turn and payload. Checked by loading deliberately broken data: the app booted and kept the valid conversation.
- A stopped answer was saved into whichever chat was open by then. `ask()` now pins the conversation id. Checked: start an answer, click New analysis; the "Stopped." turn stays with the original chat.
- Esc in the command palette also cancelled the running answer. It now stops propagation, and the global handler skips handled events. Checked.
- Enter on a sidebar delete button opened that conversation. Items are now a real open button plus a separate delete button.
- Every reload or new chat saved an empty conversation, pushing out real history (limit 40). `create()` now reuses an empty conversation.
- Enter while an answer was streaming aborted it. It now keeps the draft and shows a toast.
- The mobile sidebar was focusable while off-screen and had no focus trap. Fixed with `inert` + `visibility`, a focus trap, and focus moved on open and restored on close. The palette got a focus trap and a correct `aria-expanded`.
- Contrast: `--faint` raised to at least 4.5:1 in both themes (computed). Light `--muted` darkened. Light primary-button text and the error toast fixed.
- Screen readers: the `aria-live` regions on the whole thread and on each answer were removed. A single status region now announces "Answer ready" plus the answer text.
- Board: a refresh now updates the KPI tiles, failed deletes show a toast, focus stays in the drawer, a close/reopen race no longer blanks the charts, load errors are shown instead of "Nothing pinned yet", and the drawer slides out instead of vanishing.
- SSE: a CRLF split across two chunks is now handled. CSV: the formula-injection guard no longer skips values starting with `-<digit>`, and a UTF-8 BOM is added. Number formatting: `999950` shows as `1.00M`, `-0.04` as `0.0%`, numeric strings are accepted.
- Markdown export: escaped pipes and newlines, and the code fence adapts to the SQL. The theme value is validated. ⌘ hints show as Ctrl on non-Mac. A theme switch no longer replays chart animations. Another tab's history changes are reloaded instead of overwritten.
- Markdown renderer: headings and numbered lists added (still DOM-only). Tables remain unsupported (rules-engine answers do not use them).

### Test environment: intermittent `ModuleNotFoundError: backend.core` (found 2026-12-11)
- Cause: the machine's Python has an unrelated editable install `ecommerce-analytics-chatbot` 0.1.0 (project at `C:\Users\hiten\Documents\New folder`) whose import finder also serves a package named `backend`; the first pytest run after editing files sometimes imports that copy. A re-run passes (169/169), and the project's own virtualenv (`.venv/Scripts/python -m pytest -q tests`, as in §12) is not affected: 169 passed. Not a defect in this repo; use the virtualenv, or remove the stray install with `pip uninstall ecommerce-analytics-chatbot` (owner's choice, not done).

### Spec conflict (found 2026-12-11, not resolved)
`.ai/DO_NOT_CHANGE.md` and `.ai/SPEC.md` (original project memory, marked frozen, "changing requires explicit user approval") require: all tool execution via the official MCP SDK over stdio JSON-RPC; exactly six tools (`get_order_trends`, `get_product_category_performance`, `get_seller_performance`, `get_customer_review_analysis`, `get_payment_breakdown`, `get_delivery_performance`); a QueryPlanValidator; a ChartSelector. The rebuild keeps the six tool names and behaviour classes but adds six tools, calls tools in-process from the web app (the MCP server is a separate stdio entry point exposing the same registry) and validates in `Tool.normalise` + per-tool checks. Not changed silently further: owner to decide whether the six-tool / MCP-client contract must hold (e.g. for an assignment).

### Audit pass 2 (2026-12-11, independent reviewers on the rebuilt code) — status
Security (2b): no P0. P1/P2 fixed: pin plan size/nesting, MCP schemas, NaN in SSE, body limit, rate limiter (XFF only when trusted, IPv6 /64), read-only connection authorizer, validation errors not echoed, docs disabled. **Still open (P2):** grounding check cannot detect a correct number used with the wrong unit. Fixed later: turns are purged every 6 h and trimmed to the newest 2,000 per workspace; `Store.asked()` limited to 200 rows.
Correctness (2a), all fixed and covered by tests (`tests/test_parser.py`, `test_tools.py`, `test_api.py`):
- Retention crash on an empty period (P0) → empty-state answer.
- `get_state_performance` ignored state/seller-state filters → schema + filters fixed; several states and IBGE regions supported (`states`).
- Runner-up gap ("% lower") used the runner-up as denominator → now relative to the leader.
- Polarity: "top 10 lowest rated" returned the highest → explicit direction words win.
- "last month", "last/this quarter" unsupported → read relative to the data end, with a note.
- "2017 vs 2018", "Q1 2018 vs Q1 2017" → `compare_periods`, aligned to the same months.
- Exact category names ("health beauty", "furniture decor") were expanded into groups → exact multi-word names first; groups add a note listing members; `fashio_female_clothing` spelling fixed.
- Metric mapping: late-order counts (`late_orders` metric), cancellations (`get_order_status`), "which month", "most reviewed", "growing fastest", "cheapest shipping", "freight as percent", "how late", "hurt/harm" relationships, boleto counts.
- Relationship variables: "late delivery" no longer pairs lateness with delivery time; review score always on y; seller/category level uses late rate.
- Notes: cohort right-censoring, retention window, conditional "rare / polarised / dominates" wording.
- Sparse / partial years in short series excluded from peaks; one-valid-period series listed instead of "peaked".
- Follow-ups: "by orders", "by category", "show the slowest 5", "within 60 days", retention "by month" → cohort.
- "with at least N orders" parsed as `min_orders` (and no longer flips the sort or adds a metric).
- Share bullets/tiles only for the ranked additive metric; share denominator fixed (rule 8).
- Payments with a category filter note that whole-order payments are counted.

## 12. Environment & How to Run
- Python 3.13 venv at `.venv/` (local, gitignored). Kaggle CLI configured on the owner's machine.
```
python -m venv .venv && .venv/Scripts/python -m pip install -e .
kaggle datasets download olistbr/brazilian-ecommerce -p data/raw --unzip
.venv/Scripts/python -m backend.db.loader
.venv/Scripts/python -m pytest -q
```

## 13. Session Log (newest first)
### S-2026-12-17r — README rewritten as the repo's front page
- **Owner request:** make the README visually polished.
- **Media (`+docs/media/`, 1.9 MB total, WebP):** `banner.webp` (rendered from HTML with the app's mark and Outfit font); `preview.webp` (animated, 11 s, 960 px, 1.4 MB, cut from the owner's launch video: hook + "Ask why" chapter); six screenshots of the live site via headless Chrome (start screen dark/light, May vs April 2018 drivers, top categories Nov 2017, SQL tab, phone 390 px).
- **`~README.md`:** centred banner, tagline, live-demo button, badges (CI status, Python 3.11–3.13, FastAPI SQLite|Postgres, MCP 12 tools, MIT), quick links, animated preview; "Why Axiom" three-column pillars; captioned screenshot gallery; "What it can answer" table; quick start; Mermaid flow diagram + data model/definitions/tools/LLM safety; Vercel deploy table; configuration in a collapsible block; API; tests table (now includes `test_store.py`, `test_runtime_db.py`); layout (adds `core/`, `deploy/`, `app.py`); limitations; credits (adds psycopg). Removed the stale "Previous version" demo link.
- **Checks:** every factual claim checked against code (15 s deadline and 4-query semaphore in `backend/tools/common.py`, routes, Pearson/Spearman, MCP server path); all local image/file links resolve; all section anchors exist; rendered with GitHub's Markdown API (`mode=markdown`) + Mermaid 11 in headless Chrome: badges on one row, diagram renders, no console errors. Committed and pushed to `master` on owner request.

### S-2026-12-17q — Loose ends that needed no owner input
- **One rebuild command:** `deploy/build_runtime_db.py` now also runs `build_info_snapshot.py`, so the slim database and `public/assets/data/info.json` are refreshed together (README updated). Rebuild leaves both files byte-identical (gzip `mtime=0`; git saw no change).
- **CI checks the snapshot:** `test_start_screen_snapshot_matches_live_info` no longer needs `data/olist.db`; without it, it unpacks the committed slim database (proven to answer identically). Verified by hiding `data/` locally: 2 passed, 1 skipped (the full-vs-slim comparison).
- **`.gitattributes`:** `+*.gz binary`. (I first overwrote the file by mistake; the original two rules were restored before anything was committed.)
- **Neon:** deleted my test rows: 3 turns (dummy id `0123…cdef`: 2; the browser pane's workspace: 1), 0 pins. Neon now holds 0 turns, 0 pins. Connection string piped, not printed; temp file deleted.
- **Not fixable without the owner:** LLM key on Vercel; the `.ai/` spec decision; Neon free-tier wake time (paid plan or always-on compute); repo growth of 53 MB per data rebuild (Git LFS would need enabling in GitHub and Vercel settings). Full idle cold start still not measured.
- **Checks:** pytest 185 passed, 5 skipped; ruff clean. Committed and pushed to `master` on owner request; CI checked.

### S-2026-12-17p — Start-screen data no longer waits for the server
- **Problem:** the order count, starter questions, sparklines and year ring came only from `/api/info`, served by the (possibly cold) function.
- **Change:** `+deploy/build_info_snapshot.py` writes `public/assets/data/info.json` (1,730 bytes): `/api/info` output minus the `llm` flag (server configuration). `public/assets/js/main.js`: `loadSnapshot()` draws from that CDN file first; `loadInfo()` then applies the live answer (status dot, mode pill); `showData()` redraws starters/ring only if the data differs, so nothing replays. `tests/test_runtime_db.py`: snapshot must equal live `/api/info` on the full DB (fails with "run python deploy/build_info_snapshot.py" when stale). `.vercelignore`: `data` → `/data` (the bare rule also dropped `public/assets/data/`, giving a 404 on the first deploy).
- **Checks:** pytest 185 passed, 5 skipped; ruff clean; `node --check` ok. Local browser: 4 starters, ring, "99,441 orders", no console errors. Production (`axiom-joe123guq`, CLI): `info.json` 200 from CDN; browser: starters 4, "99,441 orders", pill "Connected to Olist dataset", no console errors.
- **State:** committed and pushed to `master` on owner request; git deploy checked.

### S-2026-12-17o — First visit no longer waits for the server
- **Problem:** every page file (HTML, CSS, JS, fonts) was served by the Python function (`X-Vercel-Cache: MISS`, `no-cache`), so a cold function (~1.1 s unpack + 0.6 s import + runtime boot) blanked the whole page; Neon's free compute also sleeps when idle and wakes on the first question.
- **Change:** `git mv frontend public` — Vercel serves `public/` from its CDN (Vercel FastAPI docs via Context7); `backend/main.py` `FRONTEND` → `public` (FastAPI still serves it locally/Docker), `Dockerfile` `COPY public`, README paths. `vercel.json`: `public/**` excluded from the function bundle; CDN headers replicate the app's security headers (CSP identical, X-Frame-Options, nosniff, Referrer-Policy, Permissions-Policy, HSTS) plus 7-day caching for fonts/vendor/img. `backend/main.py` lifespan starts a background `store.ping()` when the store is Postgres, so Neon wakes while the visitor reads the start screen.
- **Checks:** pytest 184 passed, 5 skipped; ruff clean; local uvicorn serves `/` and assets 200. Production deployment `axiom-7fx5v0oij` (CLI): `/`, `app.css`, `main.js` → 200, `Cache-Control: public, max-age=0, must-revalidate` (Vercel static), `X-Vercel-Cache: HIT` from the second request, CSP and HSTS present; page fetch 0.15 s once cached (one 5.8 s outlier from local network); `/api/health` ok (postgres). Browser pane: page renders, follow-up "Top categories in Nov 2017" answered, no console errors (CSP intact).
- **Not measured:** a full idle cold start of function + Neon [UNVERIFIED]; the data parts of the start screen (dataset line, year ring) still wait for `/api/info` from the function.
- **State:** committed and pushed to `master` on owner request; the resulting git deploy was checked (see below).
- **Correction:** earlier final messages said the local dev server on port 8765 was still running; the app had stopped it on 2026-12-16 22:45 UTC (preview_list).

### S-2026-12-17n — Live site broken by git deploys; restored
- **Found during an owner-requested check:** `/api/health` → `degraded`, `database: FileNotFoundError`. Cause: the Vercel project **is** connected to the GitHub repo (git alias `axiom-git-master-hahardik.vercel.app`; S-2026-12-17l said it was not — wrong). The pushes to `master` (merge `6b778fa`, `fa8d140`) built production from git, where `deploy/olist.runtime.db.gz` is ignored, so the app had no analytics database.
- **Restore:** `vercel rollback` refused (Hobby plan: only one step back, 402). Redeployed from local disk (`vercel deploy --prod`, deployment `axiom-qmxfvaxku`) → health ok, store postgres ok.
- **Owner decisions and fixes:** commit the slim database so git deploys are self-contained (`deploy/olist.runtime.db.gz`, 53 MB, now tracked; `.gitignore` keeps only the build's intermediate files out); README gains a "Deploy on Vercel" section and a `DATABASE_URL` row; `+LICENSE` (MIT, Hardik Gautam, matching `pyproject.toml`); GitHub repo homepage changed to https://axiom-seven-lovat.vercel.app (was `axiom-hahardik.vercel.app`, behind Vercel Authentication).

### S-2026-12-17m — PR #1 merged into master
- **Owner request:** "merge it". https://github.com/gautamhardik/AXIOM/pull/1 (`overhaul` → `master`; title and description updated earlier today to cover the deployment work) merged with a merge commit at 2026-12-17T09:45:53Z, merge commit `6b778fa`, head `dccafde`. Checks before merge: tests on Python 3.11/3.12/3.13, docker, Vercel all passed; CodeRabbit skipped. Branch `overhaul` kept. Local `master` fast-forwarded to `origin/master`.
- Committed to `master` on owner request ("Commit to master").

### S-2026-12-17l — Committed and pushed
- **Owner request:** "commit and push it". Branch `overhaul`, pushed to `origin` (github.com/gautamhardik/AXIOM): `c0d5be0..0ceff63`.
- **Commits:** `5aa13ed` frontend (top-bar brand, year ring, audit fixes; `crystal.js` removed); `af59fb5` backend hardening, Postgres store, Vercel entrypoint/config, slim-DB build script, tests; `0ceff63` chronicle + archives; this entry in a follow-up commit.
- **Kept out of git:** `deploy/*.gz` (built 53 MB database; rebuild with `python deploy/build_runtime_db.py` before `vercel deploy`), `.vercel/`, `.env.local` (`.gitignore`). Diff scanned for connection strings and keys before committing: none.
- **Note (corrected in 17n):** the Vercel project IS connected to the GitHub repo; pushes to `master` deploy production.

### S-2026-12-17k — Faster cold start on Vercel
- **Measured first (Vercel logs, timing print added to `app.py`):** first request after a deploy 9.0 s; of that, unpacking the xz copy of the full 230 MB database took 6.4 s, imports 0.6 s.
- **Finding:** runtime code reads only 7 tables (`fact_orders`, `fact_items`, `sellers`, `products`, `order_reviews`, `order_payments`, `dataset_info`); `geolocation` (1,000,163 rows), raw `orders`, `customers`, `order_items` and the category translation are only used to build the fact tables.
- **Change:** `+deploy/build_runtime_db.py` builds `deploy/olist.runtime.db.gz` (those 7 tables, VACUUM, journal_mode DELETE; 118.6 MB raw, 55.3 MB gzip-6, ~4 s to build). `~app.py` unpacks it with stdlib gzip (0.56 s locally) instead of xz; `-deploy/olist.db.xz`; `~vercel.json`, `~.vercelignore`. `+tests/test_runtime_db.py`: (1) every `FROM`/`JOIN` table in backend code is kept; (2) 18 questions covering 11 of 12 tools run in separate processes on the full and the slim database → identical rows and summaries.
- **Checks:** pytest 184 passed, 5 skipped (Neon half, needs `TEST_DATABASE_URL`); ruff clean. Live (deployment `axiom-dwqp7nn4j`): unpack 1.06–1.10 s on Vercel (was 6.4 s); first request after deploy 1.0 s (was 9.0 s; Vercel had pre-started instances, so this is not a pure cold start); health ok with Postgres store; `/api/info` 99,441 orders; "Review score distribution for health beauty" → 4.23/5, 62.6 %, 8,654 (same as the demo recording).
- **Not measured:** a true cold start after long idle [UNVERIFIED, expected about 1.1 s unpack + 0.6 s import + runtime boot + Neon wake-up]. One test turn from the live check (fake workspace id) remains in Neon until the 30-day purge.

### S-2026-12-17j — Store on Neon Postgres (live)
- **Why:** on Vercel, follow-up questions read the previous turn from the app store (`backend/engine/pipeline.py:226`, `store.last_turn`), and pins live there too; with SQLite in `/tmp` both are per-instance and lost on recycle. (Correction to 17i: the chat list is kept in the browser, `frontend/assets/js/store.js`, and was never at risk.) Owner chose Neon.
- **Change:** `~backend/core/store.py` — same API; uses Postgres via psycopg 3 when `DATABASE_URL` (or `POSTGRES_URL`) is a postgres URL, else SQLite as before. Schema shared (identity ids / double precision on Postgres), `?`→`%s` rewrite, `INSERT … RETURNING id` instead of `lastrowid`, autocommit + `prepare_threshold=None` (Neon pooler is PgBouncer; psycopg docs via Context7), one reconnect-and-retry on a dropped connection, `ping()`. `~backend/core/config.py` (`DATABASE_URL`, `POSTGRES_URL`, `database_url`), `~backend/main.py` (`/api/health` adds `store: {backend, ok}`), `~pyproject.toml` (+`psycopg[binary]>=3.2,<4`), `+tests/test_store.py` (store contract on SQLite always, on Postgres when `TEST_DATABASE_URL` is set, in a throwaway schema).
- **Checks:** pytest 182 passed, 5 skipped (the Postgres half); ruff check + format clean.
- **Provisioning:** owner's own Neon account (GitHub sign-in), not the Vercel Marketplace integration. `neonctl` (9.19.3) browser login by the owner; created Neon project `axiom` (id `hidden-waterfall-48708600`, aws-us-east-1, Postgres 18; owner's other projects untouched). Pooled connection string piped from `neonctl connection-string --pooled` into `vercel env add DATABASE_URL --sensitive` for Production and Preview (Development rejected sensitive vars; not needed). The string was never printed; the temp file holding it was deleted.
- **Test fix:** Neon's pooled endpoint rejects startup `options`, so `tests/test_store.py` uses the direct host for its throwaway schema (`-pooler.` removed). Store tests: 10/10 passed with `TEST_DATABASE_URL` set (86 s, network latency); the app's own pooled path checked separately (ping, add_turn, last_turn).
- **Live check (deployment `axiom-508pd0kxu`):** `/api/health` → `store: {backend: postgres, ok: true}`; "Show monthly revenue for 2017" then "what about 2018?" in one conversation → "Monthly revenue — 2018" (context carried); pin created (201) and listed; Neon held 2 turns + 1 pin for the test workspace; test rows deleted.
- **Also:** `~.env.example` documents `DATABASE_URL`. Cold-start unpack later cut to 1.1 s (S-2026-12-17k).

### S-2026-12-17i — Deployed the app on Vercel
- **Owner request:** "Deploy it on Vercel" → owner chose the AXIOM app itself (not a video page).
- **Live:** https://axiom-seven-lovat.vercel.app (Vercel project `hahardik/axiom`, created 2026-12-17, account gautamhardik; production deployment `axiom-f2gpy5qbz`). Public production alias; per-deployment URLs are behind Vercel Authentication.
- **Problem:** `data/olist.db` is 230 MB; Vercel CLI uploads are capped at 100 MB on Hobby and functions can only write to `/tmp` (Vercel docs via Context7). **Method:** shipped `deploy/olist.db.xz` (62.7 MB, xz preset 6, 143 s to pack); new root `app.py` (Vercel FastAPI entrypoint) unpacks it to `/tmp/axiom/olist.db` on a cold start (4.1 s locally), sets `DATA_DIR=/tmp/axiom` and `TRUST_PROXY_HEADERS=true`, then imports `backend.main:app`. `vercel.json` includes `deploy/olist.db.xz`, `frontend/**`, `backend/**`, maxDuration 60; `.vercelignore` drops `.venv`, `data`, `tests`, `docs`, `.ai`, `.env*`. Backend code unchanged; local/Docker run unchanged.
- **Files:** `+app.py`, `+vercel.json`, `+.vercelignore`, `+deploy/olist.db.xz`, `~.gitignore` (`.vercel`, `.env.local` added by the CLI). `.vercel/` and `.env.local` (short-lived CLI token) are local only. Redeployed once after adding `.env.*` to `.vercelignore`, since the first upload ran after the CLI wrote `.env.local`.
- **Checks (live, curl + browser pane):** `/api/health` → ok, database ok, llm false; `/` 200; `/assets/css/app.css` 200; `/api/info` total_orders 99,441; chat stream "Show monthly revenue for 2017" → R$ 5,962,902.01 total, peak Nov 2017 R$ 987,765.37, +549%, same as local. Browser pane: answer card + chart rendered, no console errors.
- **Limits:** conversation history and pins live in `/tmp` and are lost when an instance is recycled; each instance has its own copy. Cold start adds the unpack time (~4 s measured locally; [UNVERIFIED] on Vercel). Offline mode only (no LLM keys set on Vercel).
- **Next:** decide whether to commit the deploy files (the 63 MB `.xz` is large for git; could be excluded and rebuilt before deploy).

### S-2026-12-17h — Launch video v2 from the owner's recording
- **Owner request:** turn the owner's own edited screen recording into a launch video: motion graphics, transitions, background, light music.
- **Input:** `../Untitled Project 1.mp4` (owner-supplied, 2026-12-17 02:23): 89.85 s, 3840×2400, 60 fps, H.264; audio track silent (-91 dB). Already contains zooms and motion blur. Contents mapped from 1 fps sheets: start screen → monthly revenue 2017 → top categories Nov 2017 + Table/SQL → watches gifts by month → "Why did May 2018 peak?" drivers → compare by state → AOV by month → orders by day of week → clear chat → dark theme → worst on-time delivery by state → top categories in AL → review distribution for health beauty → clear.
- **Method (project's own code, in `../AXIOM-video/`; libraries: Remotion 4.0.549 + @remotion/transitions, numpy/scipy for audio):** edit copy `public/launch-src.mp4` (1920×1200, 60 fps, x264 CRF 14, GOP 30; ffmpeg 57 s); `src/launch2/timeline.json` (shared timing), `src/launch2/Launch2.tsx` (composition `Launch2`, 1920×1080, 60 fps, 4,428 frames = 73.8 s): intro (logo assembles, rings, light sweep, "Ask your data anything."), hook (99,441 count-up, question typed into the composer), 7 chapters cut from the recording (side layout with tilted window + kinetic caption, or full layout with a caption card that folds into a chip), background follows the app theme (cross-fades to night when the recording switches to dark), outro (logo, "Ask. See. Understand.", three factual chips), custom zoom-blur and slide-blur transitions (24 frames). `audio/music.py`: original synthesised track (no samples), 96 BPM, D–Bm–G–A, pad, sub bass, soft kick with sidechain, plucked arpeggio with ping-pong delay, hats from chapter 3, claps and bell motif from chapter 4, whooshes on all 8 cuts, glass pings on the logo; `public/launch-music.wav` −16.2 LUFS integrated, −3.9 dBFS peak (ffmpeg ebur128). Clicks found in the spectrogram (note ends, sidechain step, kick transient) were fixed.
- **Checks:** `tsc --noEmit` clean; 15 stills reviewed before rendering; wordmark clipping in intro/outro fixed. First full render's 1 fps sheet showed the accent word "Light" as a solid block once the background turned dark (React updating the `background` shorthand reset `background-clip: text`); fixed with `backgroundImage`, frame 2950 re-checked, re-rendered.
- **Result:** `../AXIOM-video/out/axiom-launch-v2.mp4`, copied to `../AXIOM Launch Video.mp4` (53.8 MB): 1920×1080, 60 fps, 4,428 frames, 73.81 s, H.264 CRF 16 + AAC 256 kb/s; −16.3 LUFS, −3.8 dBFS peak (ebur128); ffmpeg freezedetect (0.5 s) found no frozen stretches. Render ~ background task, no render processes left; 9.5 GB RAM free after.
- **Not verified:** listening by a person (the music was checked only by spectrogram and loudness meter); playback on other devices.

### S-2026-12-17g — Order flow reverted
- **Owner request:** "revert"; asked what to revert, owner chose the Order flow only (keep Year ring, brand, audit fixes).
- **Changes:** `- frontend/assets/js/flow.js`; `~ frontend/index.html` (`canvas#flow` removed); `~ frontend/assets/js/main.js` (flow hooks removed); `~ frontend/assets/css/app.css` (`.flow` block removed); `~ backend/main.py` (`flows` and `_route_flows()` removed from `/api/info`); `~ tests/test_api.py` (flows test removed). State is again that of S-2026-12-17d plus nothing else.
- **Verified:** `.venv` pytest → 177 passed; ruff clean; `node --check` all JS; dev server restarted; `/api/info` keys = dataset, llm, starters, trends, version; headless Chrome (`ring_check.py`) dark + light: ring labels, Q4 2017 preview 17,280, hover Aug 2017 4,193, 0 draw calls idle, no page errors, no phone overflow. Prototype videos remain in `../AXIOM-design-options/order-flow/` for reference.
- **Dead end recorded in §9.**

### S-2026-12-17f — Order flow built (Glacier)
- **Owner choice:** build the Order flow direction in the Glacier palette (not Dusk).
- **Changes:** `~ backend/main.py` (`/api/info` gains `flows`: top 250 seller-state -> customer-state routes of delivered orders with late share, from `_route_flows()`, cached with the other start-screen data; first call 2.0 s on real data, then from memory); `+ tests/test_api.py::test_info_serves_route_flows_for_the_background`; `+ frontend/assets/js/flow.js` (2D canvas behind the interface: Brazil to the right of the question box anchored on SP, states glow by volume, 60 largest routes as arcs, 420 dots in proportion to orders, teal on time / coral late from each route's late share; states named in the question light their routes; asking pulls the flow into the new answer's avatar, following it as the chat scrolls and fading on arrival; 30% presence behind a chat; still frame under reduced motion; hidden at <=960 px; hidden in forced colours); `~ frontend/index.html` (`canvas#flow`); `~ frontend/assets/js/main.js` (start after `/api/info`, focus on input, gather on ask, chat/hero level); `~ frontend/assets/css/app.css` (`.flow`). Light theme uses darker teal and coral so the flow reads on the light background.
- **Real figures used:** SP->SP 30,834 orders (4.6% late), SP->RJ 8,188 (14.1% late), SP->MG 7,469 (5.3% late); same as the S-2026-12-17e query.
- **Verified (headless Chrome, scratchpad `flow/record_app.py`, real app, no injection):** dark + light 1280×800, typing "How late are orders from São Paulo sellers to RJ?" lights SP and RJ routes; gather reaches the answer avatar; ~60 fps on the start screen (headless); reduced-motion still frame; 375 px phone: flow hidden, no overflow; no page errors. Videos `../AXIOM-design-options/order-flow/axiom-built-glacier-{dark,light}.mp4`.
- **Seen in passing (pre-existing parser limit, §11 P2):** that question answered for sellers in SP only, with a note that several states were mentioned; the SP -> RJ route itself is not a supported filter combination.
- **Checks:** `.venv` pytest → 178 passed; ruff check + format clean; `node --check` all JS. Dev server restarted (backend changed). Not committed.

### S-2026-12-17e — Prototype "Order flow" (background, colour, transitions)
- **Owner feedback:** after S-2026-12-17d the design felt like it had no creativity left: no distinctive background, colours, animation or transitions. Read: removing decorative motion was an over-correction; the owner wants bold motion that is also meaningful.
- **Data (read-only query, scratchpad `flows.json`):** seller state → customer state routes for delivered orders, with each route's late share: 412 routes, 96,994 order–seller pairs, overall late share 6.7%; SP→SP 30,834 (late 4.6%), SP→RJ 8,188 (late 14.1%), SP→MG 7,469 (5.3%).
- **Prototype (scratchpad `flow/flow.js`, injected into the running app by Playwright with CSP bypassed; no app code changed):** a 2D canvas behind the interface; Brazil drawn to the right of the question box, anchored on SP; states glow by volume; the 60 largest routes drawn as faint arcs; ~420 particles travel the routes in proportion to real volume, teal = on time, coral = late (route's real late share). Typing a state code or name lights its routes; sending a question pulls the flow into the box; in the chat the flow continues at 32% behind the conversation. Two colour moods: Glacier (current) and "Dusk" (deep blue-black, warm amber accent and buttons, teal data, coral late).
- **Output:** `../AXIOM-design-options/order-flow/order-flow-{glacier-dark,dusk-dark,glacier-light}.mp4` (Playwright recordings, 45 s, 1280×800, converted with ffmpeg) and typing/answer stills. No page errors.
- **Known gaps of the prototype:** the gather effect is partly hidden because the composer moves to the dock at the same time; the ring and the map compete for attention on the start screen; light theme flow is faint.
- **Next:** owner verdict on the direction and palette before building it into the app.

### S-2026-12-17d — Year ring built; decorative motion removed
- **Owner choice:** option C "Year ring" (S-2026-12-17c). Earlier feedback: motion and 3D must make sense for the product.
- **Changes:** `+ frontend/assets/js/ring.js`; `- frontend/assets/js/crystal.js`; `~ frontend/index.html` ("Live" badge and headline word spans removed; `figure.ring-wrap` with canvas and caption); `~ frontend/assets/js/main.js` (ring started/stopped with the start screen, fed from `/api/info` trends; composer input and example cards preview the months they cover; card tilt, KPI/pin light, placeholder typing, send flight and background energy removed); `~ frontend/assets/js/bg.js` (speed-up removed); `~ frontend/assets/css/app.css` (crystal, badge, headline reveal, tilts, sheens, turning border, sparkline draw, row stagger removed; entrance shortened to a 6 px fade; ring styles added; unused keyframes checked: none missing, none unused).
- **Figures cross-checked with SQL on `data/olist.db` (read-only):** 2017 total 43,428; Q4 2017 17,280; Aug 2017 4,193; Nov 2017 (peak) 7,289; Jan 2017 to Aug 2018 96,211 — all equal to what the ring shows.
- **Verified (headless Chrome, scratchpad `ring_check.py`):** dark + light 1440×900, 375×812, reduced motion; labels at rest: peak, Jan 2017, Aug 2018; typing "What was revenue in Q4 2017?" shows "Oct 2017 to Dec 2017 · 17,280 orders" and turns Q4 to the front; pointing at card 1 shows 2017 (43,428); pointing at a bar shows that month; 0 WebGL draw calls during 1 s idle (loop stops); ring disposed when a question is asked and rebuilt on New chat; no page errors; no phone overflow; cards end at 829 px of 853 px at 1440×900. A first run found the loop could stop before the bars began rising (light theme showed no labels); fixed.
- **Checks:** `.venv` pytest → 177 passed; ruff clean; `node --check` all JS. Not committed.
- **Next:** owner review in a normal browser window; then commit.

### S-2026-12-17c — Data-driven 3D: three rendered options
- **Owner choice:** replace the decorative ice crystal with 3D built from the data (over "remove 3D, calm motion").
- **Data (read-only query on `data/olist.db`, scratchpad `data3d.json`):** delivered orders per customer state per month, Jan 2017 to Aug 2018: 20 months, 27 states, 96,211 orders; top states SP 40,406, RJ 12,310, MG 11,319, RS 5,328, PR 4,903. Peak month Nov 2017: 7,289 orders (SP 2,899).
- **Options rendered** into the real start screen (Playwright, CSP bypassed for the mock only, three.js from the app's vendor folder; heights on a square-root scale): A "Brazil map" (hexagonal pillars at approximate state centroids over a dot lattice), B "Order landscape" (one ridge per top-8 state over months), C "Year ring" (20 monthly bars around a ring, peak highlighted). Each has a caption naming what it shows and labels on the largest values; the "Live" badge is hidden to give the object room.
- **Output:** `../AXIOM-design-options/data-3d/data-3d-options.png` (board) and `{a,b,c}-{dark,light}.png`. No app code changed. Mock script `opt3d/scene.js` in the session scratchpad.
- **Fit:** at 1440×900 the cards end at 847 px of an 853 px thread (tight); the build will need the hero spacing retuned.
- **Next:** owner picks A, B or C; then build it with motion tied to questions (answer about a state/period highlights it) and remove the crystal.

### S-2026-12-17b — Brand moved to the top bar
- **Owner request:** the brand sat in the sidebar, which the owner keeps folded; move it to the main page and make it stand out.
- **Changes:** `~ frontend/index.html` (sidebar head now shows a "Chats" label and the fold button; top bar starts with the brand lockup: inline six-facet "Prism" mark + "Axiom" wordmark, then a divider, the status pill and the chat title); `~ frontend/assets/css/app.css` (old `.brand*` sidebar rules removed; new `.brand-lock` block: mark turns in on load, a light runs around the six facets every 6 s, soft glow behind it, turns 60° on hover; wordmark rises in and a band of light crosses it on load and on hover; phones hide the chat title, <=360 px shows the mark only; forced-colours and reduced-motion rules); `~ frontend/assets/js/main.js` (clicking the brand opens a new chat without a page reload).
- **Verified (headless Chrome, scratchpad `brand.py`):** 1440×900 dark with folded sidebar, light with open sidebar, hover state, 375×812 top bar; no page errors, no horizontal overflow. Not committed.
- **Owner feedback recorded (same day):** the background colour works, but the animations, transitions and the 3D crystal "do not make sense" for this product. Rule: motion and 3D must carry meaning from the data or the app's state, not decoration. Direction to be chosen by the owner before more motion work.

- Earlier 2026-12-17 entries (S-2026-12-17a … S-2026-12-17a): [`chronicle_archive/session_log_2026-12-17.md`](chronicle_archive/session_log_2026-12-17.md)
- Older entries (S-2026-12-12a … S-2026-12-16): [`chronicle_archive/session_log_2026-12-12_to_16.md`](chronicle_archive/session_log_2026-12-12_to_16.md)

## 14. Glossary
| Term | Meaning |
| :--- | :--- |
| MCP tool | parameterised query function exposed over the Model Context Protocol |
| Fast path | router branch that runs the deterministic fallback agent before any LLM |
