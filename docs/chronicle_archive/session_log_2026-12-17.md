# Session log archive: 2026-12-17 (earlier entries)

Moved verbatim from PROJECT_CHRONICLE.md §13.

### S-2026-12-17a — Audit pass 4 and design/motion upgrade (in progress)
- **Intent (owner):** audit again for production grade, then improve design, UX, animations, transitions and 3D.
- **Baseline (commands run 2026-12-17, branch `overhaul` @ `c0d5be0`, clean tree):** `.venv/Scripts/python -m pytest -q tests` → 172 passed in 20.2 s; `ruff check .` clean; `ruff format --check .` → 1 file would be reformatted; `node --check` on all `frontend/assets/js/*.js` passes. Dev server started from the parent folder's launch config on port 8765.
- **Found by reading code + browser pane (1440×900, 375×812, both themes):**
  - `charts.js` `theme()` reads CSS variables that no longer exist (`--rule`, `--font-ui`, `--panel`; leftovers of an earlier design): chart grid lines use Chart.js defaults, chart text uses `system-ui` instead of Outfit, PNG export always has a white background (dark-theme PNG has light text on white).
  - `message.js` error card uses class `btn-ghost`, which has no CSS rule (unstyled "Try again").
  - Start screen at 1440×900: the example cards are cut by the bottom fade (content taller than the thread area).
  - Cached answers show the original query time in the chart footer ("10 rows in 6897 ms") next to "0.05 s" elapsed.
- **Backend review (independent, read-only; probed with TestClient against a scratch app DB): no P0, 1 P1, 6 P2.** Sound: static path traversal, security headers on all responses, CORS, workspace scoping, bound SQL parameters + read-only connection, 28-question crash fuzz, SSE framing.
- **Backend fixes made (`~ backend/main.py`, `~ backend/api/routes/pins.py`, `~ backend/tools/common.py`, `~ docker-entrypoint.sh`, `~ README.md`, `~ .env.example`, `~ tests/test_api.py`):**
  - P1: a pin whose `kind` does not fit its tool returned 500 (`KeyError` in `present`) → now 422, nothing stored.
  - Pin store calls moved off the event loop (`asyncio.to_thread`); `/api/health` exempt from the rate limiter; chunked body over 64 KB now 413 (was a confusing 422; the old check was dead code); `HEAD /` now 200 (was 405); `GZipMiddleware` (min 1 KB; event streams stay uncompressed); HSTS header when the request is HTTPS (directly, or `X-Forwarded-Proto` with `TRUST_PROXY_HEADERS`); a cached query reports 0 ms instead of the first run's time.
  - Entrypoint honours `DATA_DIR`/`DB_FILENAME`, checks the data folder is writable and no longer hides the real build error. README pin sentence corrected; proxy setting documented.
  - Result: `.venv` pytest → 177 passed (5 new tests); `ruff check` + `ruff format` clean.
- **Backend items left open (owner decision / deployment):** no lockfile or pinned image digest; client-chosen workspace ids allow unbounded `app.db` growth (pins have no TTL); vendor assets cached 7 days without a content hash; CI does not run the container.
- **Frontend review (independent, read-only): no P0, 7 P1, 13 P2; no DOM sink fed by server or stored data.**
- **Frontend fixes made (`~ frontend/index.html`, `~ assets/css/app.css`, `~ assets/js/{main,message,charts,board,store,api,bg,crystal,theme}.js`):**
  - Charts: variable names corrected (`--line`, `--font`, `--surface`); a chart that cannot be drawn shows a message; charts in a reopened chat are drawn without animation and only when near the screen (was: every chart at once, animated).
  - History: when browser storage is full the least recently used chats are dropped a few at a time and a toast says so (was: half the list by creation order, silently); scatter points sampled to 400 in history.
  - Stream: network failure shows a plain message and gives the question back to the box; stopping after the numbers arrived keeps the answer; the reader is cancelled if a handler fails; `online` reloads info and board; info retries every 8 s while the server is down.
  - Accessibility: names on the three rail buttons; visible focus ring on the question box and search; arrow keys move between Chart / Table / SQL; forced-colours rules; reduced-motion frame redrawn after a resize (crystal and background); error toasts stay 6 s.
  - Other: no start-screen flash on reload (`html.booting`); programmatic scrolls are instant; only new sidebar items animate; "Refresh all" cannot be double-run; a failed pin un-highlights its button; software-only WebGL falls back to the plain background (`failIfMajorPerformanceCaveat`); footer no longer says "0 rows" for chart-only results.
- **Frontend items left open:** three.js (692 KB, now gzipped in transit) still loads at boot for the background; Chart.js loads on every visit; `style-src 'unsafe-inline'` remains (a few `style=` attributes); ARIA tabs lack `aria-controls`/`tabpanel`; small `--ink-3` text on the light background is below 4.5:1 by the reviewer's estimate [UNVERIFIED]; streamed LLM text is re-rendered per chunk; Markdown tables unsupported; no stall timeout on a hung stream.
- **Design / motion / 3D changes (Glacier palette, type and layout kept):**
  - Crystal (`crystal.js` rewritten): refraction with colour dispersion against a procedural sky, sharper glints, 4 orbiting shards, 64 drifting dust points, grow-in on open, drag to spin with inertia, brightens while typing or on focus; canvas extends beyond its layout box; light-theme palette deepened; context-loss handling.
  - Background (`bg.js`): moves faster and slightly brighter while an answer is being computed (own clock, no jump).
  - Start screen: fits 1440×900 without cutting the cards (measured: grid bottom 789 px, thread bottom 853 px); headline words arrive one by one with a light sweep; placeholder types the example questions; sparklines draw in; "Live" dot pulses.
  - Chat: bars/points arrive in sequence on first draw; one highlight slides between result tabs; KPI tiles lean to the pointer with a light spot and a top hairline; avatar turns inside a ring while answering; progress box shimmer; send arrow lifts off; "jump to latest" button; New chat glides the question box back to the start screen; table rows fade in; toasts slide out.
  - Sidebar: active-chat marker, New chat sheen, icon hovers.
- **Verified (headless installed Chrome via Playwright, 1440×900 dark + light, 375×812; script and PNGs in the session scratchpad, not in the repo):** no console or page errors; chart font = Outfit and grid colour = `--line` in both themes; tab highlight positioned; no horizontal overflow on phone; screenshots reviewed (start screen, typing, answer, table, back home, phone). The in-app browser pane is throttled, so animation timing was not judged there.
- **Final checks:** `.venv` pytest → 177 passed; `ruff check` + `ruff format --check` clean; `node --check` on all JS passes. **Not committed.**
- **Side effects, no content change:** `ruff format .` reformatted one comment inside a code block of the frozen `.ai/SPEC.md`; reverted with `git checkout -- .ai/SPEC.md` (file identical to `HEAD`). Rule: format `backend tests` only, as CI does. Test and lint runs rewrote `.pytest_cache/` and `.ruff_cache/`; the running dev server rewrote `data/olist.db-shm` (all git-ignored).
- **Next:** owner review of the look and motion in a normal browser window; decide on the open items above; commit / push.
