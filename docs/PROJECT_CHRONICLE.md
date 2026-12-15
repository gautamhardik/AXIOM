# Project Chronicle — AXIOM

> **Last updated:** 2026-12-11 · **Status:** IN-PROGRESS · **Headline result:** backend rebuilt; UI rebuilt in the owner-chosen "Glacier" design (third design; first two rejected) with 3D ice-crystal, motion layer and collapsible sidebar and the owner-chosen "Prism" logo; pre-demo check done (S-2026-12-11i); 172/172 tests pass
> **Full history:** [`docs/chronicle_archive/`](chronicle_archive/) (none yet)

**How to read this file.** Sections 0–2 tell you where things stand. Sections 3–7 describe the system, inputs, outputs and results. Sections 8–11 are lessons. Section 13 is the session log.

---

## 0. Briefing (read this first)
- **Task:** AXIOM is a chat-style analytics assistant that answers plain-English business questions over the public Olist Brazilian e-commerce dataset (2016–2018), returning a narrative, a chart and the underlying table.
- **Where we are:** repo cloned from `github.com/gautamhardik/AXIOM` (`master` @ `37f0126`). Audit pass 1 found many correctness, security and packaging defects (§11). The backend was rebuilt (§3) and a new frontend written on local branch `overhaul`. Audit pass 2 (security + correctness) findings are fixed (§11). Committed locally as `f2d56f3` on `overhaul` (145 files, +11,410 / −16,293); not pushed.
- **What the system is:** FastAPI backend over SQLite built from the Olist CSVs plus two derived fact tables; 12 parameterised analytics tools (also served over MCP); a deterministic question parser; optional LLM tier (any OpenAI-compatible provider) used only to plan unmapped questions and to write narratives that pass a number-grounding check; static frontend. All code is the project's own; libraries: FastAPI, Uvicorn, Pydantic, httpx, MCP SDK, Chart.js 4, three.js 0.170, Outfit / Geist Mono fonts (OFL), all self-hosted.
- **Main strategic fact:** the original test suite passed 47/47 while the app answered many questions wrongly (filters ignored, wrong units, wrong sort). Passing tests here did not mean correct answers; the query battery in §7 is the real check.
- **Next decision:** owner review of the demo GIF (`~/Downloads/axiom-demo.gif`, S-2026-12-12a), then a PR / merge of `overhaul` into `master` (branch pushed 2026-12-16, head `8550e38`).
- **Rules you must not break:** §8 rows 1–3 (revenue definition, no LLM-written SQL, no fabricated numbers).

## 1. Project Overview
| Item | Value |
| :--- | :--- |
| Goal | Correct, production-grade analytics chatbot with a polished chat UI |
| Users | Analysts / reviewers exploring the Olist dataset; portfolio project of the owner |
| Success metric | Every battery question in §7 answered with correct numbers, honoured filters, correct chart type; tests + lint green; no P0/P1 audit findings open |
| Constraints | Runs offline with no API keys (`AGENT_MODE=fallback`); SQLite only; no heavy frameworks |

## 2. Current State & Next Steps
**Live / pending:** owner review of the Glacier build (S-2026-12-11f). Designs 1 ("instrument panel") and 2 ("Atlas") were rejected by the owner, see §9. Design picked by the owner from rendered mockups: light green, then refined toward "glacier / marble / clear water".

**Prioritised queue:**
1. ~~[P0] Packaging, data bootstrap, wrong numbers, ignored filters~~ — done (R2).
2. ~~[P0] Security: XSS, inline handlers, CORS, unscoped deletes~~ — done (R2/R3).
3. ~~[P1] LLM tier rewrite~~ — done; narration is buffered and number-checked before display (R3).
4. ~~[P1] New chat UI~~ — built and checked in the browser pane: dark + light themes, Chart / Table / SQL tabs, pin + board, command palette, mobile 375 px (sidebar drawer, no overflow after fix).
5. ~~[P1] Audit pass 3~~ — done: frontend review (no XSS) and backend review (~250 questions vs raw SQL; every number it compared matched; parsing/intent defects fixed, see §11). Optional next: a fourth independent pass.
6. ~~[P1] UI redesign after two owner rejections~~ — done (S-2026-12-11f): Glacier design chosen from 6 + 4 + 6 + 3 rendered mockups; built and checked in the browser pane (desktop, 375 px phone, light and dark, board, command menu).
7. ~~[P2] Truthful README, `.gitignore`~~ — done. `.ai/` kept for now: it holds the original frozen spec, which conflicts with the rebuild (§11 "Spec conflict"); owner decides.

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
| Frontend | static SPA, vanilla ES modules, strict CSP (no inline script). Design "Glacier" (S-2026-12-11f): full-window WebGL background (`assets/js/bg.js`: domain-warped "clear-water" light lines, faint marble veins, icy teal wash; drawn at half resolution, ~30 fps, paused in background tabs, single still frame under reduced motion); frosted white panels; Outfit for all text, Geist Mono for SQL; light theme (icy) and dark theme (deep teal "glacier night"); start screen = centred headline, the one composer (moved into the start screen, docked at the bottom during a chat), 4 suggestion cards with real monthly sparklines from `/api/info` `trends`; chat = gradient user bubble, assistant avatar, KPI cards, Chart / Table / SQL pill tabs; board drawer; command menu. Motion (S-2026-12-11g, `assets/js/crystal.js` + CSS "motion" block): three.js ice-crystal cluster on the start screen (6 faceted hexagonal points, flat-shaded fresnel/specular shader, turns and follows the pointer, stops when the start screen closes); staggered start-screen entrance; cards tilt in 3D with a pointer sheen; composer border light turns while focused; the composer glides to the dock via a View Transition when the first question is asked; theme switch spreads as a circle from the toggle; bubbles, answer parts, KPI cards and chips enter in sequence; tab panels fade; restored chats open with no animation and no count-up; all motion off under reduced motion. Collapsible sidebar (S-2026-12-11h): desktop toggle button and Ctrl/Cmd+B fold it to a 72 px icon rail (animated grid column, choice kept in `localStorage["axiom.sidebar"]`), tooltips from one body-level `.rail-tip` element, clicking the rail search icon expands and focuses search; phones (<=960 px) keep the slide-in drawer. Logo "Prism" (owner pick of 6): six-facet ice crystal seen from above; `i-logo` symbol (filled facets), bare in the sidebar (turns 60° on hover), on a deep-teal tile for the answer avatar and `assets/img/mark.svg` favicon (`?v=4`); wordmark stays Outfit | `frontend/index.html`, `frontend/assets/{css,js,vendor,fonts,img}` |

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
| R11 | 2026-12-12 | Demo recording (GIF) via the Chrome extension recorder | `~/Downloads/axiom-demo.gif`: 13,575,771 bytes, GIF89a, 46 frames, 1440×731; export options: watermark, action labels, progress bar, click indicators all off; first frame checked (clean) | owner review pending |
| R10 | 2026-12-11 | Pre-demo check: cold start, 44-question API battery + follow-ups + stream + pins, scripted click-through of every UI feature, 375 px, dark, logs, console | Cold start: server up <1 s, first `/api/info` 1.9 s then 0.2 s (curl, port 8000). Battery: 0 failures, 0 non-200 except empty question → 422 (expected). Server time before cache: greetings 2 ms, time series ~0.5 s, category/seller rankings 2.2–4.8 s; after cache + warm-up (14.4 s in background, log line `Warm-up done`) starter questions 0.01–0.14 s. Browser: new chat, starter, tabs, PNG/CSV/Markdown downloads, copy SQL/answer, pin, board open/refresh (both pins re-run)/close, suggestion chip, ask again, command menu, search, delete chat, theme, sidebar collapse, stop mid-answer then ask again, `/` focus, empty-send guard, char counter, reload restores chats; server logs: no errors; `.venv` pytest 172 passed | committed `38c8d34` (local) |
| R9 | 2026-12-11 | Collapsible sidebar + six logo options and a brand-system board | `.venv` pytest → 170 passed; ruff clean; `node --check` all JS; browser pane: collapse → 72 px, no overflowing items, tooltip shows, Ctrl+B toggles, state survives reload, rail search click expands and focuses, dark mode, 375 px drawer 300 px with labels and no overflow; boards rendered to `../AXIOM-design-options/brand/logos-1.png`, `logos-2.png`, `brand-system.png` | owner picked logo 2 "Prism"; applied (sidebar, avatar, favicon checked in browser pane and headless at 128/32/16 px) |
| R8 | 2026-12-11 | Motion + 3D crystal; `/api/info` summary cached per database file with a partial response if the first query hits the deadline (was a 500 under load); focus no longer scrolls the start screen; stale delayed scroll guarded; restored KPIs skip count-up | `.venv` pytest → 170 passed (new `test_info_is_cached_and_survives_a_slow_first_query`); ruff clean; `node --check` all JS; browser pane: question from start screen moves composer to dock, no console errors, KPIs final values, 375 px no overflow; headless 1440×900 screenshots of crystal in both themes | owner review pending |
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
### S-2026-12-16a — Pushed to GitHub
- Committed `8550e38` (clear chat, answer scroll, lighter compositing) and pushed branch `overhaul` to `origin` (github.com/gautamhardik/AXIOM, new branch, 6 commits on top of `master` @ `37f0126`). `master` untouched; no PR opened.

### S-2026-12-12f — Clear chat
- **Owner request:** a clear-chat option.
- **Changes:** `~ frontend/index.html` (top-bar "Clear" button, trash icon, before Export); `~ frontend/assets/js/main.js` (`clearChat()` deletes the open chat from local history and returns to the start screen; the button needs a second click within 3 s, label shows "Click to confirm" in red; empty chat → "Nothing to clear yet."; command-menu action "Clear this chat"); `~ frontend/assets/css/app.css` (`.btn-glass.armed`).
- **Verified (headless Chrome, scratchpad `clear.py`):** empty chat shows the toast; after one answer, first click arms (2 messages kept), second click → 0 messages, 0 sidebar chats, start screen, title "New chat", toast "Chat cleared", no page errors. Not committed.

### S-2026-12-12e — App restarted
- Dev server restarted on port 8765 at owner request (it had been stopped by the desktop app). No code changes; S-2026-12-12d fixes still uncommitted. While the server runs, SQLite keeps rewriting `data/olist.db-shm` (shared-memory index; not tracked, no data change).

### S-2026-12-12d — Answer opens at its start; lighter compositing
- **Owner report:** app lags (theme switch, everything); a new answer jumps to its chart, owner must scroll up to read it.
- **Measured (Playwright + installed Chrome, 1440×900 @2x, script in session scratchpad):** before: headed window 57 fps idle / 60 theme switch / 56 answering; answer's question bubble 383 px above view. The in-app browser pane and an occluded Chrome window ran at 0.5–2 fps (background throttling), so the pane is not a fair speed test. CPU load 54%, 10.8 GB RAM free, GPU 3D <5% at the time.
- **Changes:** `~ frontend/assets/js/main.js` (on the first result, scroll the question to the top of the thread and stop following the bottom; narration no longer pulls the view down; no scroll at the end); `~ frontend/assets/css/app.css` (removed `backdrop-filter` from 8 glass elements whose fill is 70–95% opaque, so the blur was hardly visible but recomputed every background frame; kept on composer, palette, scrims); `~ frontend/assets/js/crystal.js` (pixel ratio cap 2 → 1.5).
- **After (headless Chrome):** 59.7 fps idle, 59.3 theme switch, 57.7 answering; question bubble 10 px from the thread top after the answer. Not committed.

### S-2026-12-12c — App restarted for owner
- Committed Mist + edge fade as `e77bfa5` (local `overhaul`, not pushed). Restarted the dev server on port 8765 at owner request; SQLite runtime files (`data/*.db-shm`, `*.db-wal`) changed as a side effect, no code changes. Next: owner choice of demo-video take.

### S-2026-12-12b — Light-mode background "Mist"; card edge fade
- **Owner feedback:** light-mode background motion barely visible; example cards cut by a hard line above the footer.
- **Changes:** `~ frontend/assets/css/app.css` (`.thread` mask fades top 18 px / bottom 40 px instead of a hard cut); `~ frontend/assets/js/bg.js` (light palette replaced by owner-chosen "Mist": cols `#d6ebeb #bcdfdf #a2d1d1 #eef9f9 #ffffff`, lines 0.9, veins 0.1, glow 0.3; shader gained `uTint`/`uGlowCol` uniforms, both default to the line colour so dark mode renders as before).
- **Process:** a stronger palette was tried and reverted by the owner; variants Caustics / Aurora / Mist were previewed live via a temporary `?bg=` switch (removed); comparison image `../AXIOM-design-options/light-background-options.png`, chosen look `light-mist-balanced.png`.
- **Also noted:** owner reported lag; measured CPU 87% and WSL using 5.3 GB from the owner's other work, app JS heap about 4 MB; owner chose to keep all animations.
- **Video work in progress:** `../AXIOM-video/` (Remotion project, Playwright recorder); take 1 (CDP screencast, about 20 fps) kept in `raw-take1/`; a 60 fps screen-capture take captured another window in front and was deleted; re-record pending owner's go-ahead.
- **Not committed.**

### S-2026-12-12a — Demo recorded in Chrome
- **Intent:** owner connected the Chrome extension and asked for the demo "like a real user".
- **Setup:** app started with `uvicorn backend.main:app --port 8000`; warm-up logged `Warm-up done in 42.2 s` (slower than the 14.4 s earlier; machine busier); Chrome window 1440×900 (viewport 1440×731); theme set to light and sidebar open before recording.
- **Walk-through recorded (46 of max 50 frames):** start screen with crystal and card hover → typed "Which states have the worst on-time delivery?" (composer glides to the dock, answer, KPI cards) → Table and SQL tabs → Chart → pin → typed "Show monthly revenue for 2017" (line chart, tooltip on the Nov 2017 peak) → follow-up "now only for SP" (Follow-up chip, SP-only figures) → board drawer → Escape → theme to dark → sidebar folded to the rail → Ctrl+B → Ctrl+J new chat ending on the dark start screen.
- **Output:** R11 in §6. A GIF has no sound and frames are captured per action, so animations play as steps, not continuous motion.
- **Cleanup:** Chrome tab closed; server stopped. Running the server touched SQLite `-shm`/`-wal` files under `data/` (git-ignored).
- **Next:** owner review; a continuous WebM via Playwright is still available if a smoother video is wanted.

### S-2026-12-11j — Demo recording attempt (blocked)
- **Intent:** owner asked to record the demo through the Chrome extension.
- **Done:** started the app on port 8000 (`uvicorn backend.main:app --port 8000`) for the recording, then stopped it. Running it touched SQLite runtime files `data/app.db-shm`, `data/olist.db-shm`, `data/olist.db-wal` (WAL/shared-memory files, git-ignored under `data/`; no data change).
- **Problem:** the Chrome extension was not connected (two attempts, both "not connected"). No recording made.
- **Plan when unblocked:** GIF via the extension's recorder with watermark, action labels and progress bar off; walk-through: start screen → starter card → Chart/Table/SQL → follow-up → pin/board → theme → sidebar collapse. Alternative offered: a WebM video via Playwright driving the installed Chrome (needs the `playwright` Python package in a separate folder, owner approval required for the download).
- **Next:** owner connects the extension or picks the video route.

### S-2026-12-11i — Pre-demo check of every feature
- **Intent:** owner will record a demo; make sure nothing fails on camera.
- **Method:** cold start on port 8000 (README command); scripted API battery (`scratchpad/demo_check.py`: 6 starters, 29 likely demo questions, 9 edge cases, 2 follow-up chains, SSE stream, pins); scripted in-page click-through on the preview server (desktop and 375 px); server logs and browser console. Results in §6 R10.
- **Found and fixed:**
  1. Category and seller rankings took 2.2–4.8 s (the item-level CTE is materialised and auto-indexed twice per query) → in-memory result cache in `backend/tools/common.run` (key: DB path + mtime + SQL + params; 256 entries, ≤5,000 rows each; callers get copies) and a background warm-up of the start-screen questions at startup (`WARM_UP` setting, off in tests). Query SQL itself unchanged.
  2. Years from 2030 on were not recognised (regex `20[12]\d`), so "revenue in 2030" answered for all years → any `20xx` counts (not after "top/first/last"); a summary row of all zeros/empties now gives the empty-state message instead of "Revenue was — … orders 0".
  3. "Which cities…" silently answered by state → note "City-level rankings aren't available, so this is grouped by customer state."
  4. Wording: "Orders is highest on Monday" / "SP has the highest customers" → "The most orders come on Monday…" / "SP has the most customers" (count units use most/fewest; hours use "at").
  5. SQL tab showed ragged 16-space indentation for category/seller queries → `tidy_sql` evens out deep indentation (normal column alignment kept).
  6. Command menu listed a question twice (suggested and recent) → de-duplicated.
  7. Phone: "New chat" in the drawer left the drawer open → closes it; chart toolbar overflowed the card at 375 px (406 px in 343 px) → wraps.
  8. View Transitions: aborted transitions left an unhandled promise rejection in the console; when the browser's next frame is late the theme/composer change was delayed and quick repeat theme clicks could land on the wrong theme → promises caught, 250 ms fallback applies the change, pending theme tracked.
- **Not changed (by design):** "Categories compared 74" = 73 named categories + "uncategorized" (`dataset_info` counts 73). Language model is off (no API keys set); all answers come from the rules engine.
- **Tests:** +3 (`test_query_results_are_cached_per_database_file`, `test_out_of_range_year_and_city_questions_say_so`, info cache test earlier) → 172 passed; ruff clean; `node --check` all JS.
- **Demo notes for the owner:** start the server and wait ~15 s for the `Warm-up done` log line; the app reopens the last chat on load, so press New chat (Ctrl+J) or use a fresh browser profile for a clean start; any question asked once answers instantly afterwards until the server restarts.
- **Commit:** owner said "Commit them" → `38c8d34` "Pre-demo fixes: faster answers, clearer edge cases, phone layout" on local `overhaul`; not pushed.
- **Next:** push / PR decision.

### S-2026-12-11h — Collapsible sidebar; logo and brand options
- **Intent:** owner asked for a collapsible left sidebar, a new Axiom logo and branding, shown as visual options.
- **Changes:** `~ frontend/index.html` (collapse button, `i-sidebar` icon, `data-tip` labels); `~ frontend/assets/js/main.js` (`setCollapsed`, `toggleCollapsed`, Ctrl/Cmd+B, palette command, rail tooltip, rail search click); `~ frontend/assets/css/app.css` (rail styles under `min-width: 961px`, `.rail-tip`, `.only-desktop`). Outside the repo: mockup `scratchpad/brand/index.html` (loads Google Fonts for comparison only; the app stays self-hosted) and images in `../AXIOM-design-options/brand/`.
- **Logo options:** 1 Facet (A from two ice facets), 2 Prism (hexagonal crystal), 3 Axis (chart line in a tile), 4 Shard (slanted ice shard), 5 Monogram (lowercase a with ice sparkle), 6 Summit (glacier peak). Each shown on light and dark, as app icon at 76/44/24 px and in one colour. Brand board: 8-colour palette, gradient, Outfit + Geist Mono, three tagline options, voice rules.
- **Problems:** first render of options 3 and 5 one-colour versions were solid blobs (CSS filter on a tile logo) → drew dedicated one-colour symbols. Rail search did nothing (hidden input cannot take focus) → click handler expands first, focuses next frame. CSS `::after` tooltips would be clipped by the sidebar's `overflow: hidden` → single body-level tooltip.
- **Owner decision:** "Prism is fine" → applied: `~ frontend/index.html` (`i-logo` symbol, favicon `?v=4`), `~ frontend/assets/img/mark.svg`, `~ frontend/assets/css/app.css` (`.brand-mark`, `.avatar`). Wordmark kept in Outfit (the Sora wordmark in the mockup would need another self-hosted font). Tests 170 passed.
- **Commit:** owner said "Commit it" → `git add -A` + commit `f2d56f3` "Rebuild AXIOM: correct analytics backend and new Glacier chat UI" on local `overhaul`, author = repo git identity, no co-author trailer. Pre-commit checks: no `.env`/DB/secrets among added files (key fields in `.env.example` empty; regex scan for API-key patterns found none); `data/`, `.venv/`, caches ignored. Not pushed.
- **Next:** push / PR decision.

### S-2026-12-11g — Motion, transitions and a 3D ice crystal
- **Intent:** owner asked for smooth effects, transitions and suitable 3D elements.
- **Changes:** `+ frontend/assets/js/crystal.js`; `~ frontend/assets/js/main.js` (View Transitions helper, circular theme reveal, composer glide, card tilt, crystal start/stop, focus without scroll, guarded delayed scroll, composer resize after move); `~ frontend/assets/js/message.js` (no count-up when restoring); `~ frontend/assets/css/app.css` (crystal, motion block, view-transition rules, `.still`); `~ frontend/index.html` (crystal canvas); `~ backend/main.py` (`/api/info` cache per DB path, partial response on query deadline); `~ tests/test_api.py` (+1 test).
- **Results:** R8 in §6.
- **Problems found while testing:** (1) `/api/info` returned 500 when the dataset-summary query hit the 15 s deadline on a busy machine (seen in server log during headless screenshots) → cached + partial response; (2) focusing the composer scrolled the start screen so the headline was hidden on short screens → `focus({preventScroll: true})`; (3) a scroll-to-bottom queued when opening a chat could fire after switching to a new chat in a paused tab → checks the chat is still open; (4) one scripted edit corrupted `crystal.js` (empty search string) → file rewritten in full. Screens captured from the hidden browser pane can show half-finished animations; headless Chrome with a virtual-time budget gives reliable stills.
- **Next:** owner review; commit/push decision.

### S-2026-12-11f — Owner-chosen "Glacier" design, built into the app
- **Intent:** owner rejected "Atlas" ("what would anyone like in this"); asked for visual options, said background, colour and typography matter most, and that the app must look professional.
- **Process:** rendered mockups (`scratchpad/proto/index.html`, three.js shaders, headless Chrome screenshots at 1440×900) sent as images, outside the repo in `../AXIOM-design-options/`: round 1, six directions (orb, aurora, skyline, dusk, lagoon, silk) → owner liked lagoon (green) but too deep; round 2, four lighter greens → liked sea glass and mint mist; round 3, six professional variants → asked to combine A (sea glass) and F (pistachio, Outfit); round 4, three tunings → chose the cooler one and asked for a "glacier, marble, clear water" feel; one more tuning (fine marble veins, clearer light lines) then built.
- **Changes:** `~ frontend/index.html` (new structure: background canvas, start-screen slot for the composer, cards grid); `~ frontend/assets/css/app.css` (rewritten); `+ frontend/assets/js/bg.js`, `- frontend/assets/js/hero.js`; `~ frontend/assets/js/{main,message,charts}.js`; `~ frontend/assets/img/mark.svg`; `+ frontend/assets/fonts/outfit-latin-wght-normal.woff2`, `+ OFL-Outfit.txt` (npm `@fontsource-variable/outfit` 5.3.1), `- newsreader / schibsted-grotesk` fonts and licence texts; `~ backend/main.py` (`/api/info` `trends`); `- backend/db/map_points.py`, `- frontend/assets/data/orders-map.bin`, `- tests/test_map_points.py`; `~ README.md` (fonts line, map lines removed).
- **Results:** R7 in §6.
- **Problems:** a starter card ("Does slow delivery hurt reviews?") first matched the delivery series; matching order fixed so it shows average review. Intermittent pytest import error traced to the machine's environment (§11).
- **Next:** owner review in the app; then commit/push decision.

### S-2026-12-11e — UI redesign ("Atlas") after owner rejection
- **Intent:** owner disliked the first UI's typography, colours and background; asked for research and a plain, elegant, distinctive design.
- **Research:** a public frontend-design guideline listing common template defaults to avoid, threejs.org, shader-background and chat-UI write-ups (web search); the previous UI matched several of those defaults (§9).
- **Changes:** `~ frontend/assets/css/app.css` (rewritten: tokens, type, layout); `~ frontend/assets/js/hero.js` (rewritten: dataset map instead of globe); `~ frontend/assets/js/{main,message,charts}.js` (starter list, serif question headings, no avatar/bubbles, chart palette, solid bars, scroll fixes); `~ frontend/index.html`, `~ frontend/assets/js/theme.js` (light default unless OS prefers dark), `~ frontend/assets/img/mark.svg`; `+ frontend/assets/fonts/{newsreader-latin-standard-normal,schibsted-grotesk-latin-wght-normal}.woff2` + OFL texts (from npm `@fontsource-variable/*` 5.3.1); `- frontend/assets/fonts/{geist-latin-wght-normal,instrument-serif-*}.woff2`; `+ backend/db/map_points.py`, `+ frontend/assets/data/orders-map.bin`, `+ tests/test_map_points.py`; `~ README.md`.
- **Results:** R6 in §6.
- **Problems:** top bar widened the main grid column on phones (fixed: `grid-template-columns: minmax(0,1fr)` on `.main`); start screen opened scrolled down on phones (fixed: scroll to top on show, no scroll-to-bottom for empty chats); Schibsted tabular figures space commas widely (tabular figures removed from KPIs and tables); map stayed blank in a hidden tab because animation frames are paused (fixed: draw final frame when `document.hidden`). Screenshots taken mid smooth-scroll look faded; not a colour bug.
- **Next:** owner review of the design; then commit/push decision (§2).

### S-2026-12-11d — Audit pass 3 and fixes
- **Intent:** third independent review (frontend code/UX/security; backend answers vs raw SQL) and fix everything confirmed.
- **Changes:** `~ frontend/assets/js/{main,store,util,api,board,palette,charts,markdown,theme}.js`, `~ frontend/assets/css/app.css`, `~ frontend/index.html`; `~ backend/tools/{common,metrics,analytics,registry}.py` (exclude_categories, min/max_value, region and delivery-status groups, status by group, new metrics, payment order totals, products count); `~ backend/engine/{parser,present,pipeline,vocab,fmt}.py`; `~ backend/core/store.py`, `~ backend/main.py`; `~ README.md`, `~ .gitignore`; tests +40.
- **Results:** R5 in §6. Real-data values checked in this round (tool output): revenue outside SP R$ 8,153,864.95 (reviewer's raw SQL: same); revenue since Jun 2018 R$ 2,562,607.96 (same); Black Friday 2017 R$ 149,916.58 (same); 1-star reviews 9,406 review rows (reviewer counted 9,313 orders by order-average — different unit, both shown correctly labelled); late vs on-time average review 2.27 vs 4.29 (reviewer: 2.27).
- **Problems:** browser kept stale JS (no Cache-Control) → headers added; mobile main column overflow → grid `minmax(0,1fr)`.
- **Next:** owner decisions (§2); optional fourth review pass.

### S-2026-12-11c — New UI, audit pass 2, fixes
- **Intent:** build the new chat UI; run independent security and correctness reviews; fix findings.
- **Changes:** `+ frontend/index.html`, `+ frontend/assets/{css/app.css, js/*.js, vendor/*, fonts/*, img/mark.svg}`, `- frontend/{app.js, style.css}`; `~ backend/tools/{common,metrics,analytics,registry}.py` (states filter, share denominator, `late_orders`, `get_order_status`, compare_periods any metric + sort order + validation + notes); `~ backend/engine/{parser,present,pipeline,vocab}.py`; `~ backend/api/*`, `~ backend/main.py`, `~ backend/mcp/server.py`, `~ backend/llm/*` (security round); `~ tests/*` (+36 tests).
- **Results:** R3, R4 in §6. Real-data spot checks (tool output, 2026-12-11): Jan–Aug 2017 vs Jan–Aug 2018 revenue R$ 2,993,456.13 → R$ 7,218,125.12 (+141%); orders placed 99,441, canceled 625 (0.6%); late orders 2017: 2,453 (late rate 5.7%); seller late rate vs avg review Spearman ρ −0.47 (n = 804).
- **Problems:** an LLM test expected the old "replace" event; updated to assert the invented number never reaches the client.
- **Also:** `~ frontend/assets/js/charts.js` (horizontal-bar axis ticks no longer rotate; fewer ticks on board cards); `~ frontend/assets/css/app.css` (mobile: grid column `minmax(0,1fr)` fixed a 407 px main column in a 375 px viewport; mode pill hidden ≤ 600 px; `overflow-x: clip`); `~ backend/main.py` (Cache-Control: `no-cache` for pages/app code, `no-store` for `/api`, 7 days for fonts/vendor/img — the browser had kept stale JS because no header was sent); `~ README.md` (rewritten: only verified claims; removed MIT badge pointing to a missing LICENSE, 47/47, zoom/PDF/Playwright claims); `~ .gitignore`; `+ tests/test_api.py::test_cache_headers`; `~ backend/core/store.py` + `~ backend/main.py` (periodic purge, per-workspace cap) + test → 129 tests pass.
- **Next:** audit pass 3 results → fixes; owner decisions in §2.

### S-2026-12-11b — Backend rebuild
- **Intent:** fix all pass-1 findings at the root.
- **Changes:** `+ backend/tools/*`, `+ backend/engine/*`, `+ backend/llm/*`, `+ backend/core/store.py`, `+ backend/api/deps.py`, `+ backend/api/routes/pins.py`, `+ backend/db/facts.sql`, `+ backend/db/setup.py`, `~ backend/db/{loader,connection,schema.sql}`, `~ backend/main.py`, `~ backend/mcp/server.py`, `~ backend/core/config.py`, `~ pyproject.toml`; `- backend/{agents,analytics,semantic,dashboard,models}`, `- backend/mcp/{tools,client.py,semantic_tool.py}`, `- backend/db/bootstrap.py`, `- old tests/`. New `tests/` (6 files).
- **Results:** R2 in §6. Deps now: fastapi, uvicorn, pydantic(-settings), httpx, mcp (no pandas/numpy/sqlglot/google-genai).
- **Decisions:** keep the six original tool names (assignment contract) and add five; geolocation table dropped (unused); forecasts refused (historical data); pins scoped by browser workspace id.
- **Next:** audit pass 2; new frontend.

### S-2026-12-11 — Clone, baseline, audit pass 1
- **Intent:** owner asked for a loop of audit → fix → re-audit until production grade, then a new chat UI.
- **Changes:** `+ docs/PROJECT_CHRONICLE.md`; branch `overhaul` created. Data downloaded to `data/raw/` (gitignored), DB built.
- **Results:** R0, R1 in §6; findings in §11 (sources: query battery script output, three parallel review passes).
- **Next:** wait for SQL-layer audit, then fix.

## 14. Glossary
| Term | Meaning |
| :--- | :--- |
| MCP tool | parameterised query function exposed over the Model Context Protocol |
| Fast path | router branch that runs the deterministic fallback agent before any LLM |
