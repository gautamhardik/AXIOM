// Conversation history kept in localStorage (this browser only).

import { uid } from "./util.js";

const KEY = "axiom.conversations.v2";
const MAX_CONVS = 40;
const MAX_TURNS = 40;
const MAX_ROWS = 200;

const isObj = (x) => x !== null && typeof x === "object" && !Array.isArray(x);

/** Keep only well-formed data: old, partial or edited storage must never break the app. */
function sanitizePayload(p) {
  if (!isObj(p)) return null;
  const out = { ...p };
  if (typeof out.answer !== "string") out.answer = out.answer == null ? "" : String(out.answer);
  if (!(isObj(out.table) && Array.isArray(out.table.columns) && Array.isArray(out.table.rows))) out.table = null;
  if (!isObj(out.chart)) out.chart = null;
  for (const k of ["kpis", "notes", "suggestions", "filters"]) if (!Array.isArray(out[k])) out[k] = [];
  return out;
}

function sanitize(raw) {
  if (!Array.isArray(raw)) return [];
  const out = [];
  for (const c of raw) {
    if (!isObj(c) || typeof c.id !== "string" || !/^[A-Za-z0-9-]{1,64}$/.test(c.id)) continue;
    const turns = (Array.isArray(c.turns) ? c.turns : [])
      .filter((t) => isObj(t) && typeof t.question === "string")
      .map((t) => ({ question: t.question.slice(0, 1000), payload: sanitizePayload(t.payload), error: typeof t.error === "string" ? t.error : null }));
    out.push({
      id: c.id,
      title: typeof c.title === "string" && c.title ? c.title.slice(0, 80) : "New analysis",
      createdAt: Number(c.createdAt) || Date.now(),
      updatedAt: Number(c.updatedAt) || Date.now(),
      turns,
    });
  }
  return out;
}

function load() {
  try {
    return sanitize(JSON.parse(localStorage.getItem(KEY) || "[]"));
  } catch {
    return [];
  }
}

let convs = load();
const listeners = new Set();
const trimListeners = new Set();

// Another tab changed the history: reload it instead of overwriting it on our next save.
window.addEventListener("storage", (e) => {
  if (e.key !== KEY) return;
  convs = load();
  listeners.forEach((fn) => fn(convs));
});

function save() {
  try {
    localStorage.setItem(KEY, JSON.stringify(convs));
  } catch {
    // Storage is full: let go of the least recently used chats, a few at a time, until the rest fits.
    const before = convs.length;
    let kept = [...convs].sort((a, b) => b.updatedAt - a.updatedAt);
    let saved = false;
    while (kept.length > 1 && !saved) {
      kept = kept.slice(0, Math.max(1, kept.length - Math.max(1, Math.ceil(kept.length / 5))));
      try { localStorage.setItem(KEY, JSON.stringify(kept)); saved = true; } catch { /* still too large */ }
    }
    convs = kept;
    trimListeners.forEach((fn) => fn({ removed: before - kept.length, saved }));
  }
  listeners.forEach((fn) => fn(convs));
}

function slim(payload) {
  if (!payload) return payload;
  const p = { ...payload };
  if (p.table?.rows?.length > MAX_ROWS) p.table = { ...p.table, rows: p.table.rows.slice(0, MAX_ROWS) };
  // scatter charts can carry thousands of points; history keeps a sample that still shows the shape
  if (p.chart?.points?.length > 400) {
    const step = Math.ceil(p.chart.points.length / 400);
    p.chart = { ...p.chart, points: p.chart.points.filter((_, i) => i % step === 0) };
  }
  return p;
}

export const store = {
  onChange(fn) { listeners.add(fn); },
  /** Called with { removed, saved } when old chats had to be dropped because browser storage was full. */
  onTrim(fn) { trimListeners.add(fn); },
  all() { return [...convs].sort((a, b) => b.updatedAt - a.updatedAt); },
  get(id) { return convs.find((c) => c.id === id) || null; },
  create() {
    // Reuse an empty conversation instead of piling up blank ones that would push real history out.
    const empty = convs.find((c) => !c.turns.length);
    if (empty) {
      empty.updatedAt = Date.now();
      return empty;
    }
    const c = { id: uid().replace(/[^A-Za-z0-9-]/g, "").slice(0, 32), title: "New analysis", createdAt: Date.now(), updatedAt: Date.now(), turns: [] };
    convs.unshift(c);
    const withTurns = convs.filter((x) => x.turns.length || x === c).sort((a, b) => b.updatedAt - a.updatedAt);
    convs = withTurns.slice(0, MAX_CONVS); // the least recently used chat makes room
    save();
    return c;
  },
  addTurn(id, turn) {
    const c = this.get(id);
    if (!c) return;
    c.turns.push({ ...turn, payload: slim(turn.payload) });
    c.turns = c.turns.slice(-MAX_TURNS);
    if (c.title === "New analysis" && turn.question) c.title = turn.question.slice(0, 80);
    c.updatedAt = Date.now();
    save();
  },
  rename(id, title) {
    const c = this.get(id);
    if (c) { c.title = title.slice(0, 80) || c.title; save(); }
  },
  remove(id) { convs = convs.filter((c) => c.id !== id); save(); },
};
