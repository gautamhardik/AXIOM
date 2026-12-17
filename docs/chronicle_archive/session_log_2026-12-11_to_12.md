# AXIOM chronicle archive: session log entries (moved verbatim from §13)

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

