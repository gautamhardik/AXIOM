// AXIOM front end: conversation flow, sidebar, composer, keyboard shortcuts.

import { api, streamAnswer } from "./api.js";
import { createBoard } from "./board.js";
import { destroyWithin, rethemeAll } from "./charts.js";
import { startBackground } from "./bg.js";
import { previewRing, setRingData, startRing, stopRing } from "./ring.js";
import { plainText } from "./markdown.js";
import { answerCard, userMessage } from "./message.js";
import { createPalette } from "./palette.js";
import { store } from "./store.js";
import { $, download, fmt, h, icon, modKey, prefersReducedMotion, slug, trapFocus } from "./util.js";

const els = {
  thread: $("#thread"), messages: $("#messages"), hero: $("#hero"), input: $("#composer-input"), form: $("#composer"),
  send: $("#send-btn"), title: $("#conv-title"), list: $("#conv-list"), search: $("#conv-search"), sidebar: $("#sidebar"),
  scrim: $("#scrim"), counter: $("#char-count"),
};

let starters = [];
let trends = {};
let currentId = null;
let busy = null; // AbortController of the running request
let stickToBottom = true;

// ------------------------------------------------------------------ toasts
function toast(message, isError = false) {
  const t = h("div", { class: `toast${isError ? " err" : ""}` }, icon(isError ? "info" : "check"), message);
  $("#toasts").append(t);
  const life = isError ? 6000 : 2800; // errors stay long enough to read
  setTimeout(() => t.classList.add("out"), life);
  setTimeout(() => t.remove(), life + 350);
}

const board = createBoard({ toast, onAsk: (q) => ask(q) });

// ------------------------------------------------------------------ theme
function setTheme(t) {
  document.documentElement.dataset.theme = t;
  try { localStorage.setItem("axiom.theme", t); } catch { /* ignore */ }
  rethemeAll();
}

/** Run a DOM change as a View Transition when the browser supports it and motion is welcome. */
function transition(update, cls) {
  if (!document.startViewTransition || prefersReducedMotion() || document.hidden) { update(); return null; }
  // The browser runs the update on its next frame. If that frame is late (background window, busy
  // machine), apply the change anyway after a moment; the animation is then simply skipped.
  let applied = false;
  const once = () => { if (!applied) { applied = true; update(); } };
  setTimeout(once, 250);
  if (cls) document.documentElement.classList.add(cls);
  const vt = document.startViewTransition(once);
  // A skipped or aborted transition still applies the update; only the animation is lost.
  vt.ready.catch(() => {});
  vt.finished.catch(() => {}).finally(() => cls && document.documentElement.classList.remove(cls));
  return vt;
}

// The new theme spreads out in a circle from the control that switched it.
let themeTarget = null; // the theme a pending switch is heading to, so quick repeat clicks alternate correctly
function toggleTheme(origin) {
  const current = themeTarget || document.documentElement.dataset.theme;
  const next = current === "dark" ? "light" : "dark";
  themeTarget = next;
  const r = origin?.getBoundingClientRect?.();
  const x = r ? r.left + r.width / 2 : window.innerWidth / 2;
  const y = r ? r.top + r.height / 2 : 0;
  const vt = transition(() => { setTheme(next); if (themeTarget === next) themeTarget = null; }, "vt-theme");
  if (!vt) return;
  const radius = Math.hypot(Math.max(x, window.innerWidth - x), Math.max(y, window.innerHeight - y));
  vt.ready.then(() => document.documentElement.animate(
    { clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${radius}px at ${x}px ${y}px)`] },
    { duration: 700, easing: "cubic-bezier(.2, .8, .2, 1)", pseudoElement: "::view-transition-new(root)" },
  )).catch(() => { /* transition skipped */ });
}

// ------------------------------------------------------------------ sidebar
function groupLabel(ts) {
  const d = (Date.now() - ts) / 86400000;
  if (d < 1 && new Date(ts).getDate() === new Date().getDate()) return "Today";
  if (d < 7) return "Previous 7 days";
  return "Older";
}

const seenConvs = new Set();
function renderSidebar() {
  const term = els.search.value.trim().toLowerCase();
  const convs = store.all().filter((c) => c.turns.length && (!term || c.title.toLowerCase().includes(term) || c.turns.some((t) => t.question.toLowerCase().includes(term))));
  els.list.replaceChildren();
  if (!convs.length) {
    els.list.append(h("div", { class: "conv-empty" }, term ? "No matching conversations." : "Your analyses will appear here."));
    return;
  }
  let group = null;
  for (const c of convs) {
    const g = groupLabel(c.updatedAt);
    if (g !== group) { group = g; els.list.append(h("div", { class: "conv-group" }, g)); }
    const openIt = () => { openConversation(c.id); closeSidebar(); };
    // only a chat that is new to the list slides in; search and re-renders leave the others still
    const item = h("div", { class: `conv-item${seenConvs.has(c.id) ? " still" : ""}`, "aria-current": String(c.id === currentId), title: c.title },
      h("button", { class: "label", type: "button", "aria-current": String(c.id === currentId), onclick: openIt }, c.title),
      h("button", { class: "conv-del", type: "button", "aria-label": `Delete “${c.title}”`, onclick: (e) => {
        e.stopPropagation();
        store.remove(c.id);
        if (c.id === currentId) newChat();
        else renderSidebar();
      } }, icon("trash")));
    item.addEventListener("click", (e) => { if (e.target === item) openIt(); });
    els.list.append(item);
    seenConvs.add(c.id);
  }
}

const mobileQuery = window.matchMedia("(max-width: 960px)");
let sidebarReturnFocus = null;
function syncSidebarInert() {
  els.sidebar.inert = mobileQuery.matches && !els.sidebar.classList.contains("open");
}
function openSidebar() {
  sidebarReturnFocus = document.activeElement;
  els.sidebar.classList.add("open");
  els.scrim.hidden = false;
  syncSidebarInert();
  $("#new-chat").focus();
}
function closeSidebar() {
  if (!els.sidebar.classList.contains("open")) return;
  els.sidebar.classList.remove("open");
  if (!board.isOpen) els.scrim.hidden = true;
  syncSidebarInert();
  if (mobileQuery.matches) sidebarReturnFocus?.focus?.();
}
mobileQuery.addEventListener("change", syncSidebarInert);

// Desktop: the sidebar folds into a narrow icon rail. The choice is remembered.
const collapseBtn = $("#sidebar-collapse");
function setCollapsed(on, { animate = true } = {}) {
  const app = document.querySelector(".app");
  if (!animate) app.classList.add("no-anim");
  app.classList.toggle("side-collapsed", on);
  hideTip();
  collapseBtn.setAttribute("aria-expanded", String(!on));
  const label = on ? "Expand sidebar" : "Collapse sidebar";
  collapseBtn.setAttribute("aria-label", label);
  collapseBtn.dataset.tip = `${label} (${modKey} B)`;
  try { localStorage.setItem("axiom.sidebar", on ? "collapsed" : "open"); } catch { /* ignore */ }
  if (!animate) requestAnimationFrame(() => requestAnimationFrame(() => app.classList.remove("no-anim")));
}
const isCollapsed = () => document.querySelector(".app").classList.contains("side-collapsed");
function toggleCollapsed() {
  if (mobileQuery.matches) { els.sidebar.classList.contains("open") ? closeSidebar() : openSidebar(); return; }
  setCollapsed(!isCollapsed());
}
collapseBtn.addEventListener("click", toggleCollapsed);
// Searching from the rail opens the sidebar first.
els.search.closest(".search").addEventListener("click", (e) => {
  if (!isCollapsed() || mobileQuery.matches) return;
  e.preventDefault();
  setCollapsed(false);
  requestAnimationFrame(() => els.search.focus());
});
// Rail tooltips: one element in <body>, so the narrow sidebar never clips it.
const railTip = h("div", { class: "rail-tip", role: "tooltip", "aria-hidden": "true" });
document.body.append(railTip);
function showTip(e) {
  const el = e.target.closest?.("[data-tip]");
  if (!el || !isCollapsed() || mobileQuery.matches) { hideTip(); return; }
  const r = el.getBoundingClientRect();
  railTip.textContent = el.dataset.tip;
  railTip.style.left = `${r.right + 12}px`;
  railTip.style.top = `${r.top + r.height / 2}px`;
  railTip.classList.add("on");
}
const hideTip = () => railTip.classList.remove("on");
els.sidebar.addEventListener("pointerover", showTip);
els.sidebar.addEventListener("focusin", (e) => { if (e.target.matches(":focus-visible")) showTip(e); });
els.sidebar.addEventListener("pointerleave", hideTip);
els.sidebar.addEventListener("focusout", hideTip);
els.sidebar.addEventListener("click", hideTip);

let savedSide = null;
try { savedSide = localStorage.getItem("axiom.sidebar"); } catch { /* ignore */ }
setCollapsed(savedSide === "collapsed", { animate: false });
els.sidebar.addEventListener("keydown", (e) => { if (mobileQuery.matches && els.sidebar.classList.contains("open")) trapFocus(els.sidebar, e); });

// ------------------------------------------------------------------ conversation
function showHero(show) {
  els.hero.hidden = !show;
  // One composer: centred on the start screen, docked at the bottom during a chat.
  const home = show ? $("#hero-slot") : $("#dock");
  if (els.form.parentElement !== home) {
    const hadFocus = document.activeElement === els.input;
    home.prepend(els.form);
    if (hadFocus) els.input.focus({ preventScroll: true });
    requestAnimationFrame(autosize); // the start screen gives the box a taller minimum height
  }
  if (show) {
    els.thread.scrollTo({ top: 0, behavior: "instant" });
    startRing($("#ring"));
    previewRing(els.input.value);
  } else stopRing();
  syncLatest();
}

function clearThread() {
  destroyWithin(els.messages);
  els.messages.replaceChildren();
}

function newChat() {
  abort();
  const c = store.create();
  currentId = c.id;
  const reset = () => {
    if (currentId !== c.id) return; // another chat was opened before a late transition frame
    clearThread();
    els.title.textContent = "New chat";
    showHero(true);
  };
  // leaving a chat: the question box glides back up to the start screen
  if (els.hero.hidden && els.messages.childElementCount) transition(reset, "vt-ask");
  else reset();
  renderSidebar();
  closeSidebar(); // phones: the drawer gets out of the way
  els.input.focus({ preventScroll: true });
}

function openConversation(id) {
  const c = store.get(id);
  if (!c) return newChat();
  abort();
  currentId = id;
  clearThread();
  els.title.textContent = c.title;
  showHero(!c.turns.length);
  for (const t of c.turns) {
    const q = userMessage(t.question);
    const card = answerCard(cardOpts(t.question));
    q.classList.add("still"); card.el.classList.add("still"); // history opens without entrance animations
    els.messages.append(q, card.el);
    if (t.payload) card.restore(t.payload);
    else card.error(t.error || "This answer was not saved.");
  }
  renderSidebar();
  if (c.turns.length) requestAnimationFrame(() => { if (currentId === id) els.thread.scrollTo({ top: els.thread.scrollHeight, behavior: "instant" }); });
}

function cardOpts(question) {
  return {
    question,
    toast,
    onAsk: (q) => ask(q),
    onRetry: () => ask(question),
    onPin: (payload) => board.pin(payload),
  };
}

function scrollToBottom(force = false) {
  // instant: a smooth scroll would report "far from the bottom" on its way and switch the following off
  if (force || stickToBottom) els.thread.scrollTo({ top: els.thread.scrollHeight, behavior: "instant" });
}
function showFromTop(el) {
  stickToBottom = false;
  const top = el.getBoundingClientRect().top - els.thread.getBoundingClientRect().top + els.thread.scrollTop - 16;
  els.thread.scrollTo({ top: Math.max(0, top) });
}
// A round button above the question box brings the newest message back into view.
const latestBtn = $("#to-latest");
function syncLatest() {
  const away = els.hero.hidden && els.thread.scrollHeight - els.thread.scrollTop - els.thread.clientHeight > 240;
  latestBtn.classList.toggle("on", away);
  latestBtn.tabIndex = away ? 0 : -1;
}
els.thread.addEventListener("scroll", () => {
  stickToBottom = els.thread.scrollHeight - els.thread.scrollTop - els.thread.clientHeight < 120;
  syncLatest();
}, { passive: true });
latestBtn.addEventListener("click", () => { els.thread.scrollTo({ top: els.thread.scrollHeight }); els.input.focus({ preventScroll: true }); });
new ResizeObserver(() => { $("#main").style.setProperty("--dock-h", `${$("#dock").offsetHeight}px`); syncLatest(); }).observe($("#dock"));

function setBusy(controller) {
  busy = controller;
  els.send.classList.toggle("busy", !!controller);
  els.send.setAttribute("aria-label", controller ? "Stop generating" : "Send question");
  els.send.disabled = !controller && !els.input.value.trim();
  els.thread.setAttribute("aria-busy", String(!!controller));
}

function abort() {
  if (busy) { busy.abort(); setBusy(null); }
}

async function ask(raw) {
  const question = String(raw || "").trim().slice(0, 1000);
  if (!question) return;
  if (busy) { toast("Still answering, stop it first or wait a moment.", true); return; }
  if (!currentId || !store.get(currentId)) currentId = store.create().id;
  const convId = currentId;
  if (!els.hero.hidden) transition(() => showHero(false), "vt-ask");
  else showHero(false);
  els.input.value = "";
  autosize();
  const controller = new AbortController();
  setBusy(controller);

  const qEl = userMessage(question);
  els.messages.append(qEl);
  const card = answerCard(cardOpts(question));
  els.messages.append(card.el);
  stickToBottom = true;
  scrollToBottom(true);

  let final = null;
  let failed = null;
  let partial = false; // numbers, chart and table arrived, even if the wording did not finish
  try {
    await streamAnswer(question, convId, {
      stage: (d) => { card.stage(d.label); scrollToBottom(); },
      // once the answer arrives, show it from its start (the question above it) and stop following the bottom
      result: (d) => { card.result(d); partial = true; showFromTop(qEl); },
      delta: (d) => card.delta(d.text),
      replace: (d) => card.replace(d.text),
      done: (d) => { card.done(d); final = d; },
      error: (d) => { failed = d.message; card.error(d.message); },
    }, controller.signal);
  } catch (e) {
    if (e.name === "AbortError") {
      failed = "Stopped.";
      if (partial) { card.done({}); failed = null; final = card.payload; } // keep what was already computed
      else card.error("Stopped. Ask again whenever you're ready.");
    } else {
      failed = e.status === 429 ? "Too many questions in a short time. Please wait a few seconds." : (e.message || "Network error. Check that the server is running.");
      card.error(failed);
      // nothing was answered: give the question back so it is not lost
      if (currentId === convId && !els.input.value) { els.input.value = question; autosize(); }
    }
  } finally {
    setBusy(null);
  }

  // The turn belongs to the conversation it was asked in, even if the user switched away meanwhile.
  store.addTurn(convId, { question, payload: final ? card.payload : null, error: failed });
  renderSidebar();
  if (currentId !== convId) return;
  els.title.textContent = store.get(convId)?.title || "New chat";
  if (final) $("#sr-status").textContent = `Answer ready. ${plainText(final.answer || "").slice(0, 400)}`;
  if (window.matchMedia("(pointer: fine)").matches) els.input.focus({ preventScroll: true });
}

// ------------------------------------------------------------------ composer
function autosize() {
  els.input.style.height = "auto";
  els.input.style.height = Math.min(els.input.scrollHeight, 180) + "px";
  els.input.style.overflowY = els.input.scrollHeight > 180 ? "auto" : "hidden";
  const n = els.input.value.length;
  els.counter.hidden = n < 800;
  els.counter.textContent = `${n} / 1000`;
  if (!busy) els.send.disabled = !els.input.value.trim();
}

// While a question is typed on the start screen, the year ring lights the months it covers.
els.input.addEventListener("input", () => { autosize(); if (!els.hero.hidden) previewRing(els.input.value); });

els.input.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    // While an answer is streaming, Enter keeps the draft; only the stop button cancels.
    if (busy) toast("Still answering. Use the stop button to cancel.", true);
    else els.form.requestSubmit();
  }
});
els.form.addEventListener("submit", (e) => {
  e.preventDefault();
  if (busy) abort();
  else ask(els.input.value);
});

// ------------------------------------------------------------------ start screen
const SERIES = [
  [/review|rating/i, "avg_review", "Average review per month", "star"],
  [/late|on-time|deliver/i, "late_rate", "Share of late deliveries per month", "truck"],
  [/payment|boleto|credit/i, "orders", "Delivered orders per month", "card"],
  [/categor/i, "orders", "Delivered orders per month", "chart"],
  [/./, "revenue", "Revenue per month", "trend"],
];

function sparkline(values) {
  const NS = "http://www.w3.org/2000/svg";
  const w = 200, ht = 34, max = Math.max(...values), min = Math.min(...values);
  const pts = values.map((v, i) => [(i / (values.length - 1)) * w, ht - 3 - ((v - min) / (max - min || 1)) * (ht - 7)]);
  const d = pts.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`).join(" ");
  const id = `sg${Math.random().toString(36).slice(2, 8)}`;
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("class", "spark"); svg.setAttribute("viewBox", `0 0 ${w} ${ht}`); svg.setAttribute("preserveAspectRatio", "none"); svg.setAttribute("aria-hidden", "true");
  const grad = document.createElementNS(NS, "linearGradient");
  grad.id = id; grad.setAttribute("x1", "0"); grad.setAttribute("x2", "0"); grad.setAttribute("y1", "0"); grad.setAttribute("y2", "1");
  for (const [o, op] of [["0", ".3"], ["1", "0"]]) {
    const st = document.createElementNS(NS, "stop");
    st.setAttribute("offset", o); st.setAttribute("stop-color", "currentColor"); st.setAttribute("stop-opacity", op);
    grad.append(st);
  }
  const defs = document.createElementNS(NS, "defs"); defs.append(grad);
  const area = document.createElementNS(NS, "path"); area.setAttribute("d", `${d} L${w} ${ht} L0 ${ht}Z`); area.setAttribute("fill", `url(#${id})`);
  const line = document.createElementNS(NS, "path"); line.setAttribute("d", d); line.setAttribute("fill", "none"); line.setAttribute("stroke", "currentColor");
  line.setAttribute("stroke-width", "1.8"); line.setAttribute("stroke-linecap", "round"); line.setAttribute("stroke-linejoin", "round"); line.setAttribute("vector-effect", "non-scaling-stroke");
  svg.style.color = "var(--accent)";
  svg.append(defs, area, line);
  return svg;
}

function renderStarters() {
  $("#starter-grid").replaceChildren(...starters.slice(0, 4).map((s, i) => {
    const [, key, caption, ico] = SERIES.find(([re]) => re.test(s.query));
    const values = trends[key];
    return h("button", { class: "starter", type: "button", style: `--i:${i}`, onclick: () => ask(s.query),
      // pointing at an example shows on the ring which months it would cover
      onpointerenter: () => previewRing(s.query), onpointerleave: () => previewRing(els.input.value),
      onfocus: () => previewRing(s.query), onblur: () => previewRing(els.input.value) },
      h("span", { class: "ic" }, icon(ico)),
      h("span", { class: "t" }, s.label),
      h("span", { class: "q" }, s.query),
      values?.length > 2 ? sparkline(values) : null,
      values?.length > 2 ? h("span", { class: "spark-cap" }, `${caption}, ${trends.months[0].slice(0, 4)} to ${trends.months.at(-1).slice(0, 4)}`) : null);
  }));
}

let infoRetry = null;
let shownData = ""; // the start-screen data on display, so the same numbers are not drawn twice

/** Draw the start screen's data: starters, sparklines, ring, order count. */
function showData(info) {
  const key = JSON.stringify([info.starters, info.trends]);
  if (key !== shownData) { // redraw (and replay the entrance) only when the data actually differs
    shownData = key;
    starters = info.starters || [];
    trends = info.trends || {};
    renderStarters();
    setRingData(trends);
  }
  const d = info.dataset || {};
  if (d.total_orders) {
    $("#hero-sub").textContent = `Instant answers from ${fmt(d.total_orders, "count")} Brazilian marketplace orders, with the chart, the table and the exact SQL behind every number.`;
    $("#dataset-sub").textContent = `${fmt(d.total_orders, "count")} orders`;
  }
}

// The dataset is fixed, so a static copy of /api/info ships with the page (served by the CDN). Drawing from it
// means the start screen does not wait for the server to wake up; the live answer then confirms or updates it.
async function loadSnapshot() {
  try {
    const r = await fetch("/assets/data/info.json");
    if (r.ok && !shownData) showData(await r.json());
  } catch { /* optional: the live answer still arrives */ }
}

async function loadInfo() {
  try {
    const info = await api.info();
    showData(info);
    if (info.dataset?.total_orders) $("#status-dot").className = "dot ok";
    const pill = $("#mode-pill");
    pill.hidden = false;
    pill.textContent = info.llm ? "Connected, language model on" : "Connected to Olist dataset";
    pill.title = info.llm ? "A language model plans unusual questions and writes narratives; numbers are always computed by SQL and checked." : "No language model configured: every answer is computed by Axiom's rules engine.";
  } catch {
    $("#dataset-sub").textContent = "Server unreachable";
    $("#status-dot").className = "dot bad";
    clearTimeout(infoRetry);
    infoRetry = setTimeout(loadInfo, 8000); // keep trying quietly until the server answers
  }
}

// ------------------------------------------------------------------ export
function exportConversation() {
  const c = store.get(currentId);
  if (!c || !c.turns.length) { toast("Nothing to export yet.", true); return; }
  const oneLine = (s) => String(s ?? "").replace(/\s+/g, " ").trim();
  const cellMd = (s) => oneLine(s).replace(/\|/g, "\\|");
  const lines = [`# ${oneLine(c.title)}`, "", `Exported from AXIOM on ${new Date().toLocaleString()}.`, ""];
  for (const t of c.turns) {
    lines.push(`## ${oneLine(t.question)}`, "");
    const p = t.payload;
    if (!p) { lines.push(`_${t.error || "No answer"}_`, ""); continue; }
    lines.push(p.answer || "", "");
    if (p.kpis?.length) lines.push(p.kpis.map((k) => `- **${k.label}:** ${k.display}`).join("\n"), "");
    if (p.table?.rows?.length && Array.isArray(p.table.columns)) {
      const cols = p.table.columns;
      lines.push(`| ${cols.map((x) => cellMd(x.label)).join(" | ")} |`, `| ${cols.map(() => "---").join(" | ")} |`);
      for (const r of p.table.rows.slice(0, 25)) lines.push(`| ${cols.map((x) => cellMd(fmt(r[x.key], x.unit))).join(" | ")} |`);
      if (p.table.rows.length > 25) lines.push(`\n_${p.table.total_rows} rows in total; first 25 shown._`);
      lines.push("");
    }
    if (p.notes?.length) lines.push(...p.notes.map((n) => `> ${n}`), "");
    if (p.sql) {
      const fence = "`".repeat(Math.max(3, ...[...String(p.sql).matchAll(/`+/g)].map((m) => m[0].length + 1)));
      lines.push(`${fence}sql`, p.sql, fence, "");
    }
  }
  download(`${slug(c.title)}.md`, new Blob([lines.join("\n")], { type: "text/markdown" }));
  toast("Conversation exported");
}

// ------------------------------------------------------------------ clear chat
// Deletes the open chat and returns to the start screen. From the top bar it asks for a second click first.
function clearChat() {
  const c = currentId && store.get(currentId);
  if (!c || !c.turns.length) { toast("Nothing to clear yet.", true); return; }
  store.remove(c.id);
  newChat();
  toast("Chat cleared");
}
const clearBtn = $("#clear-conv");
let clearArmed = null;
function disarmClear() {
  clearTimeout(clearArmed); clearArmed = null;
  clearBtn.classList.remove("armed");
  clearBtn.querySelector("span").textContent = "Clear";
}
clearBtn.addEventListener("click", () => {
  const c = currentId && store.get(currentId);
  if (!c || !c.turns.length) { toast("Nothing to clear yet.", true); return; }
  if (clearArmed) { disarmClear(); clearChat(); return; }
  clearBtn.classList.add("armed");
  clearBtn.querySelector("span").textContent = "Click to confirm";
  clearArmed = setTimeout(disarmClear, 3000);
});
clearBtn.addEventListener("blur", () => clearArmed && disarmClear());

// ------------------------------------------------------------------ palette & shortcuts
const palette = createPalette({
  actions: () => [
    { label: "New chat", icon: "plus", kbd: `${modKey} J`, run: newChat },
    { label: "Open board", icon: "pin", run: () => board.open() },
    { label: isCollapsed() ? "Expand sidebar" : "Collapse sidebar", icon: "menu", kbd: `${modKey} B`, run: toggleCollapsed },
    { label: "Toggle light / dark theme", icon: "moon", run: () => toggleTheme() },
    { label: "Export conversation as Markdown", icon: "download", run: exportConversation },
    { label: "Clear this chat", icon: "trash", run: clearChat },
  ],
  questions: () => starters,
  recent: () => [...new Set(store.all().flatMap((c) => c.turns.map((t) => t.question)))],
  onAsk: (q) => ask(q),
});

document.addEventListener("keydown", (e) => {
  const mod = e.metaKey || e.ctrlKey;
  if (mod && e.key.toLowerCase() === "k") { e.preventDefault(); palette.isOpen ? palette.close() : palette.open(); }
  else if (mod && e.key.toLowerCase() === "j") { e.preventDefault(); newChat(); }
  else if (mod && !e.shiftKey && !e.altKey && e.key.toLowerCase() === "b") { e.preventDefault(); toggleCollapsed(); }
  else if (e.key === "/" && !palette.isOpen && !board.isOpen && document.activeElement !== els.input && !/input|textarea/i.test(document.activeElement?.tagName || "")) { e.preventDefault(); els.input.focus(); }
  else if (e.key === "Escape" && !e.defaultPrevented) {
    if (palette.isOpen) palette.close();
    else if (board.isOpen) board.close();
    else if (els.sidebar.classList.contains("open")) closeSidebar();
    else if (busy) abort();
  }
});

$("#new-chat").addEventListener("click", newChat);
// The brand in the top bar goes home (a new chat) without reloading the page.
$("#brand").addEventListener("click", (e) => { if (e.button === 0 && !e.metaKey && !e.ctrlKey && !e.shiftKey) { e.preventDefault(); newChat(); } });
$("#open-board").addEventListener("click", () => { closeSidebar(); board.open(); });
$("#open-board-top").addEventListener("click", () => board.open());
$("#open-palette").addEventListener("click", () => palette.open());
$("#toggle-theme").addEventListener("click", (e) => toggleTheme(e.currentTarget));
$("#export-conv").addEventListener("click", exportConversation);
$("#sidebar-open").addEventListener("click", openSidebar);
$("#sidebar-close").addEventListener("click", closeSidebar);
els.scrim.addEventListener("click", closeSidebar);
els.search.addEventListener("input", renderSidebar);
store.onChange(() => renderSidebar());
window.addEventListener("online", () => { $("#status-dot").className = "dot ok"; $("#dataset-sub").textContent = "Reconnecting…"; loadInfo(); board.load(); });
store.onTrim(({ removed, saved }) => toast(saved ? `Browser storage is full: the ${removed} oldest chat${removed === 1 ? " was" : "s were"} removed to make room.` : "Browser storage is full: this chat could not be saved.", true));
window.addEventListener("offline", () => { $("#status-dot").className = "dot bad"; $("#dataset-sub").textContent = "You are offline"; });

// ------------------------------------------------------------------ boot
function boot() {
  document.documentElement.classList.remove("booting");
  for (const k of document.querySelectorAll(".kbd")) if (k.textContent.startsWith("⌘")) k.textContent = k.textContent.replace("⌘", modKey);
  syncSidebarInert();
  startBackground($("#bg"));
  const latest = store.all().find((c) => c.turns.length);
  const fromHash = location.hash.slice(1);
  if (fromHash && store.get(fromHash)) openConversation(fromHash);
  else if (latest && Date.now() - latest.updatedAt < 6 * 3600 * 1000) openConversation(latest.id);
  else newChat();
  loadSnapshot();
  loadInfo();
  board.load();
  autosize();
}

if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
else boot();

