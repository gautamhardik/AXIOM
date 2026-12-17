# Session log archive: 2026-12-12 to 2026-12-16

Moved verbatim from PROJECT_CHRONICLE.md §13 on 2026-12-17.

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

Older entries (11, S-2026-12-11 to S-2026-12-12a) moved verbatim to [`chronicle_archive/session_log_2026-12-11_to_12.md`](chronicle_archive/session_log_2026-12-11_to_12.md).

