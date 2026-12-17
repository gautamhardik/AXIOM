// Small DOM and formatting helpers. Nothing here inserts untrusted HTML.

export const $ = (sel, root = document) => root.querySelector(sel);
export const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

/** Create an element: h("div", {class: "x", onclick}, child, "text", ...) */
export function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === undefined || v === null || v === false) continue;
    if (k === "class") el.className = v;
    else if (k === "dataset") Object.assign(el.dataset, v);
    else if (k.startsWith("on") && typeof v === "function") el.addEventListener(k.slice(2), v);
    else if (k === "text") el.textContent = v;
    else el.setAttribute(k, v === true ? "" : String(v));
  }
  for (const c of children.flat()) {
    if (c === null || c === undefined || c === false) continue;
    el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return el;
}

export function icon(name, cls = "i") {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", cls);
  svg.setAttribute("aria-hidden", "true");
  const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
  use.setAttribute("href", `#i-${name}`);
  svg.append(use);
  return svg;
}

export function uid() {
  if (crypto.randomUUID) return crypto.randomUUID();
  const b = crypto.getRandomValues(new Uint8Array(16));
  return [...b].map((x) => x.toString(16).padStart(2, "0")).join("");
}

const nf0 = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
const nf2 = new Intl.NumberFormat("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export function compact(n) {
  const a = Math.abs(n);
  if (a >= 999_995_000) return (n / 1e9).toFixed(2) + "B";
  if (a >= 999_950) return (n / 1e6).toFixed(2) + "M";
  if (a >= 1e4) return (n / 1e3).toFixed(1) + "K";
  return Number.isInteger(n) ? nf0.format(n) : nf2.format(n);
}

/** Format a value by unit, mirroring backend/engine/fmt.py. */
export function fmt(v, unit, short = false) {
  if (v === null || v === undefined || v === "") return "—";
  if (isNumericUnit(unit)) {
    v = Number(v);
    if (!Number.isFinite(v)) return "—";
  }
  switch (unit) {
    case "brl": return "R$ " + (short ? compact(v) : nf2.format(v));
    case "count": return short && Math.abs(v) >= 1e5 ? compact(v) : nf0.format(v);
    case "pct": return v.toFixed(1) + "%";
    case "pct_signed": {
      const s = v.toFixed(1);
      return (Number(s) === 0 ? "0.0" : (v > 0 ? "+" : "") + s) + "%";
    }
    case "days": return v.toFixed(1) + " days";
    case "score": return v.toFixed(2) + " / 5";
    case "number": return nf2.format(v);
    case "category": return prettyCategory(v);
    case "title": return String(v).replace(/\b\w/g, (c) => c.toUpperCase());
    case "id": return String(v).slice(0, 8) + "…";
    default: return String(v);
  }
}

export function prettyCategory(s) {
  if (s === null || s === undefined || s === "") return "—";
  const t = String(s).replace(/_/g, " ").replace(/ 2$/, " (2)").replace(/^fashio /, "fashion ").replace(/^costruction /, "construction ").replace(/confort/, "comfort");
  return t.charAt(0).toUpperCase() + t.slice(1);
}

/** Short axis labels: R$ 1M, R$ 900K, 4.5, 30%. */
export function axisLabel(v, unit) {
  const trim = (x) => String(+x.toFixed(2));
  const short = (n) => {
    const a = Math.abs(n);
    if (a >= 1e6) return trim(n / 1e6) + "M";
    if (a >= 1e3) return trim(n / 1e3) + "K";
    return trim(n);
  };
  if (unit === "brl") return "R$ " + short(v);
  if (unit === "pct" || unit === "pct_signed") return trim(v) + "%";
  if (unit === "days") return trim(v) + "d";
  return short(v);
}

export const isNumericUnit = (u) => ["brl", "count", "pct", "pct_signed", "days", "score", "number"].includes(u);

export async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    const ta = h("textarea", { style: "position:fixed;opacity:0" });
    ta.value = text;
    document.body.append(ta);
    ta.select();
    const ok = document.execCommand("copy");
    ta.remove();
    return ok;
  }
}

export function download(filename, blob) {
  const url = URL.createObjectURL(blob);
  const a = h("a", { href: url, download: filename });
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

/** CSV with RFC 4180 quoting and protection against spreadsheet formula injection. */
export function toCsv(columns, rows) {
  const cell = (v) => {
    let s = v === null || v === undefined ? "" : String(v);
    // A leading = + - @ tab or CR makes spreadsheets evaluate the cell; plain numbers are left alone.
    if (/^[=+\-@\t\r]/.test(s) && !/^-?\d+(\.\d+)?$/.test(s)) s = "'" + s;
    return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  const lines = [columns.map((c) => cell(c.label)).join(",")];
  for (const r of rows) lines.push(columns.map((c) => cell(r[c.key])).join(","));
  return "\uFEFF" + lines.join("\r\n"); // BOM so spreadsheet apps read UTF-8 (accented names)
}

const FOCUSABLE = "a[href], button:not([disabled]), input:not([disabled]), textarea:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex='-1'])";

/** Keep Tab / Shift+Tab inside ``container``. Call from a keydown handler. */
export function trapFocus(container, e) {
  if (e.key !== "Tab") return;
  const f = [...container.querySelectorAll(FOCUSABLE)].filter((x) => x.offsetParent !== null || x === document.activeElement);
  if (!f.length) { e.preventDefault(); container.focus?.(); return; }
  const first = f[0];
  const last = f.at(-1);
  if (!container.contains(document.activeElement)) { e.preventDefault(); first.focus(); }
  else if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
  else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
}

export const isMac = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);
export const modKey = isMac ? "⌘" : "Ctrl";

export function slug(s) {
  return String(s || "axiom").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 60) || "axiom";
}

export function relTime(ts) {
  const d = (Date.now() - ts) / 1000;
  if (d < 60) return "just now";
  if (d < 3600) return Math.floor(d / 60) + "m ago";
  if (d < 86400) return Math.floor(d / 3600) + "h ago";
  return Math.floor(d / 86400) + "d ago";
}

export const prefersReducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

export function animateNumber(el, target, render, final, ms = 700) {
  const end = final ?? render(target);
  if (prefersReducedMotion() || typeof target !== "number" || !Number.isFinite(target) || document.hidden) {
    el.textContent = end;
    return;
  }
  const start = performance.now();
  const step = (now) => {
    const t = Math.min(1, (now - start) / ms);
    const e = 1 - Math.pow(1 - t, 3);
    el.textContent = render(target * e);
    if (t < 1) requestAnimationFrame(step);
    else el.textContent = end;
  };
  requestAnimationFrame(step);
}
