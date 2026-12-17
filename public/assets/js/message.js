// Chat messages: the user's question and the assistant's answer card.

import { chartImage, renderChart } from "./charts.js";
import { plainText, renderMarkdown } from "./markdown.js";
import { animateNumber, copyText, download, fmt, h, icon, isNumericUnit, slug, toCsv } from "./util.js";

export function userMessage(text) {
  return h("li", { class: "msg msg-user" }, h("div", { class: "bubble" }, text));
}

const KIND_ICON = { timeseries: "trend", ranking: "chart", share: "card", distribution: "star", relationship: "scatter", comparison: "trend", kpi: "spark", metadata: "info" };

/** SQL syntax colouring built from text nodes only. */
function sqlNode(sql) {
  const pre = h("pre", { class: "sql", tabindex: "0" });
  const re = /(--[^\n]*)|('(?:[^']|'')*')|\b(SELECT|FROM|WHERE|AND|OR|GROUP BY|ORDER BY|HAVING|LIMIT|JOIN|LEFT JOIN|ON|AS|WITH|CASE|WHEN|THEN|ELSE|END|IN|IS|NOT|NULL|DESC|ASC|EXISTS|DISTINCT|OVER|CAST|INTEGER)\b|\b(SUM|COUNT|AVG|MIN|MAX|ROUND|NULLIF|COALESCE|strftime|substr|julianday|ROW_NUMBER|date)\b(?=\s*\()|\b(\d+(?:\.\d+)?)\b/gi;
  let last = 0;
  let m;
  while ((m = re.exec(sql))) {
    if (m.index > last) pre.append(sql.slice(last, m.index));
    const cls = m[1] ? "cm" : m[2] ? "str" : m[3] ? "kw" : m[4] ? "fn" : "num";
    pre.append(h("span", { class: cls }, m[0]));
    last = m.index + m[0].length;
  }
  pre.append(sql.slice(last));
  return pre;
}

function tableNode(table) {
  const cols = table.columns;
  let rows = [...table.rows];
  const wrap = h("div", { class: "table-wrap", tabindex: "0", role: "region", "aria-label": "Result table" });
  const t = h("table", { class: "data" });
  const thead = h("thead");
  const tbody = h("tbody");
  let sortKey = null;
  let dir = 1;
  const draw = () => {
    tbody.replaceChildren(...rows.map((r, i) => h("tr", { style: `--r:${i}` }, cols.map((c) => h("td", { class: isNumericUnit(c.unit) ? "num" : "" }, fmt(r[c.key], c.unit))))));
  };
  const ths = cols.map((c) => {
    const th = h("th", { scope: "col", class: isNumericUnit(c.unit) ? "num" : "", tabindex: "0", "aria-sort": "none" }, c.label);
    const sort = () => {
      dir = sortKey === c.key ? -dir : (isNumericUnit(c.unit) ? -1 : 1);
      sortKey = c.key;
      rows.sort((a, b) => {
        const x = a[c.key], y = b[c.key];
        if (x === null || x === undefined) return 1;
        if (y === null || y === undefined) return -1;
        return (x > y ? 1 : x < y ? -1 : 0) * dir;
      });
      ths.forEach((o) => o.setAttribute("aria-sort", "none"));
      th.setAttribute("aria-sort", dir === 1 ? "ascending" : "descending");
      draw();
    };
    th.addEventListener("click", sort);
    th.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); sort(); } });
    return th;
  });
  thead.append(h("tr", {}, ths));
  t.append(thead, tbody);
  draw();
  wrap.append(t);
  const frag = h("div", {}, wrap);
  if (table.total_rows > table.rows.length) frag.append(h("div", { class: "table-note" }, `Showing ${table.rows.length} of ${table.total_rows} rows. Download CSV for everything shown here.`));
  return frag;
}

function kpiNode(k, instant = false) {
  const v = h("div", { class: "k-value", title: k.display });
  const cls = k.unit === "pct_signed" ? (k.value > 0 ? "pos" : k.value < 0 ? "neg" : "") : "";
  const el = h("div", { class: `kpi ${cls}` }, h("div", { class: "k-label", title: k.label }, k.label), v, k.hint ? h("div", { class: "k-hint" }, k.hint) : null);
  const animatable = typeof k.value === "number" && ["brl", "count", "pct", "pct_signed"].includes(k.unit) && Math.abs(k.value) >= 1;
  if (animatable && !instant) animateNumber(v, k.value, (x) => fmt(x, k.unit, true), k.display);
  else v.textContent = k.display;
  return el;
}

/**
 * Create an answer card. Returns a controller the stream handlers drive.
 * opts: { question, onAsk(q), onPin(payload), onRetry() }
 */
export function answerCard(opts) {
  const head = h("div", { class: "ai-head" });
  const steps = h("div", { class: "steps", "aria-label": "Progress" });
  const answer = h("div", { class: "answer skeleton" }, h("span"), h("span"), h("span"));
  const body = h("div", { class: "ai-body" }, head, steps, answer);
  const el = h("li", { class: "msg msg-ai", "aria-busy": "true" }, h("div", { class: "avatar", "aria-hidden": "true" }, icon("logo")), body);
  let payload = null;
  let text = "";
  let stepEls = [];
  let rendered = false;

  const setAnswer = (md, streaming = false) => {
    answer.className = "answer" + (streaming ? " streaming" : "");
    answer.replaceChildren(renderMarkdown(md));
  };

  function stage(label) {
    stepEls.forEach((s) => { s.className = "step done"; s.firstChild.replaceChildren(icon("check")); });
    const s = h("div", { class: "step active" }, h("span", { class: "s-ico" }), h("span", {}, label));
    stepEls.push(s);
    steps.append(s);
  }

  function renderHead(p) {
    head.replaceChildren();
    if (p.title) head.append(h("span", { class: "ai-title" }, p.title));
    (p.filters || []).forEach((f) => head.append(h("span", { class: "chip" }, f)));
    if (p.follow_up) head.append(h("span", { class: "chip follow", title: "Built on the previous question" }, "Follow-up"));
  }

  function sourceChip(src) {
    const llm = String(src || "").startsWith("llm");
    return h("span", { class: `chip src${llm ? " llm" : ""}`, title: llm ? "Narrative written by a language model; every number was checked against the query results" : "Computed by AXIOM's rules engine directly from the database" },
      icon("shield"), llm ? "Numbers checked against SQL" : "SQL verified");
  }

  function renderViz(p, instant = false) {
    if (!p.chart && !p.table && !p.sql) return null;
    const viz = h("div", { class: "viz" });
    const tabs = h("div", { class: "tabs", role: "tablist", "aria-label": "Result view" });
    const panels = [];
    const actions = h("div", { class: "viz-actions" });
    const addTab = (id, label, ico, panel) => {
      const tab = h("button", { class: "tab", role: "tab", "aria-selected": "false", type: "button" }, icon(ico), label);
      tab.addEventListener("click", () => select(id));
      tabs.append(tab);
      panels.push({ id, tab, panel });
    };
    let canvas = null;
    if (p.chart) {
      canvas = h("canvas", { role: "img", "aria-label": `${p.title || "Chart"}. Switch to the Table tab for the values.` });
      const box = h("div", { class: `chart-box${p.chart.type === "hbar" && (p.chart.labels || []).length > 12 ? " tall" : ""}` }, canvas);
      addTab("chart", "Chart", "chart", h("div", { class: "panel" }, box));
    }
    if (p.table) addTab("table", "Table", "table", h("div", { class: "panel" }, tableNode(p.table)));
    if (p.sql) {
      const defs = Object.entries(p.definitions || {});
      addTab("sql", "SQL", "code", h("div", { class: "panel" }, sqlNode(p.sql),
        defs.length ? h("div", { class: "defs" }, defs.map(([k, v]) => h("div", {}, h("b", {}, k), ": ", v))) : null));
    }
    const ink = h("span", { class: "tab-ink snap", "aria-hidden": "true" });
    const moveInk = (tab, snap = false) => {
      if (!tab.offsetWidth) return; // not laid out yet (card still detached)
      tabs.classList.add("inked");
      ink.classList.toggle("snap", snap);
      ink.style.width = `${tab.offsetWidth}px`;
      ink.style.transform = `translateX(${tab.offsetLeft}px)`;
    };
    let inkPlaced = false;
    const select = (id) => {
      panels.forEach((x) => {
        const on = x.id === id;
        x.tab.setAttribute("aria-selected", String(on));
        x.tab.tabIndex = on ? 0 : -1;
        x.panel.classList.toggle("on", on);
        if (on) { moveInk(x.tab, !inkPlaced); inkPlaced = inkPlaced || !!x.tab.offsetWidth; }
      });
      if (id === "chart" && canvas && !canvas.dataset.drawn) {
        canvas.dataset.drawn = "1";
        const drawChart = () => {
          try {
            if (!renderChart(canvas, p.chart, { still: instant })) throw new Error("no chart library");
          } catch {
            canvas.replaceWith(h("p", { class: "chart-missing" }, "The chart could not be drawn. The Table tab has every value."));
          }
        };
        if (!instant || !("IntersectionObserver" in window)) drawChart();
        else {
          // history: a chart is only drawn (without animation) once it comes near the screen
          const io = new IntersectionObserver((entries) => {
            if (entries.some((en) => en.isIntersecting)) { io.disconnect(); if (canvas.isConnected) drawChart(); }
          }, { rootMargin: "300px" });
          io.observe(canvas);
        }
      }
    };

    const btn = (ico, label, fn) => h("button", { class: "icon-btn", type: "button", title: label, "aria-label": label, onclick: fn }, icon(ico));
    if (p.chart) actions.append(btn("image", "Download chart as PNG", () => {
      const url = canvas && chartImage(canvas);
      if (url) { const a = h("a", { href: url, download: `${slug(p.title)}.png` }); a.click(); }
    }));
    if (p.table) actions.append(btn("csv", "Download table as CSV", () => download(`${slug(p.title)}.csv`, new Blob([toCsv(p.table.columns, p.table.rows)], { type: "text/csv" }))));
    if (p.sql) actions.append(btn("copy", "Copy SQL", async () => { await copyText(p.sql); opts.toast?.("SQL copied"); }));
    if (p.plan) {
      const pin = btn("pin", "Pin to board", async () => { pin.classList.add("on"); if ((await opts.onPin?.(p)) === false) pin.classList.remove("on"); });
      actions.append(pin);
    }
    tabs.append(ink);
    // arrow keys move between the result views, as in any tab list
    tabs.addEventListener("keydown", (e) => {
      const i = panels.findIndex((x) => x.tab === document.activeElement);
      const step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
      if (i < 0 || !step) return;
      e.preventDefault();
      const next = panels[(i + step + panels.length) % panels.length];
      select(next.id); next.tab.focus();
    });
    // the highlight is measured from the tab, so keep it in place when the card is laid out or resized
    new ResizeObserver(() => { const cur = panels.find((x) => x.tab.getAttribute("aria-selected") === "true"); if (cur) { moveInk(cur.tab, true); inkPlaced = true; } }).observe(tabs);
    viz.append(h("div", { class: "viz-bar" }, tabs, actions), ...panels.map((x) => x.panel));
    if (p.timing?.query_ms !== undefined) viz.append(h("div", { class: "chart-foot" }, h("span", {}, (() => { const n = p.table?.total_rows; const rows = n === undefined ? "Result" : `${n} row${n === 1 ? "" : "s"}`; return p.timing.query_ms < 1 ? `${rows}, served from memory` : `${rows} in ${p.timing.query_ms} ms`; })()), h("span", {}, p.plan?.tool || "")));
    queueMicrotask(() => select(panels[0].id));
    return viz;
  }

  function renderRest(p, instant = false) {
    const nodes = [];
    if (p.kpis?.length) nodes.push(h("div", { class: "kpis" }, p.kpis.slice(0, 6).map((k) => kpiNode(k, instant))));
    const viz = renderViz(p, instant);
    if (viz) nodes.push(viz);
    if (p.notes?.length) nodes.push(h("div", { class: "notes", role: "note" }, icon("info"), h("ul", {}, p.notes.map((n) => h("li", {}, n)))));
    if (p.suggestions?.length) {
      nodes.push(h("div", { class: "next" }, h("span", { class: "next-label" }, "Ask next"),
        p.suggestions.map((s) => h("button", { class: "suggest", type: "button", onclick: () => opts.onAsk?.(s.query) }, s.label))));
    }
    return nodes;
  }

  function result(p, instant = false) {
    payload = p;
    renderHead(p);
    if (!rendered) {
      rendered = true;
      const rest = renderRest(p, instant);
      if (p.answer) setAnswer(p.answer);
      else answer.replaceChildren(h("span"), h("span"), h("span"));
      body.append(...rest);
    }
  }

  function delta(chunk) {
    text += chunk;
    setAnswer(text, true);
  }

  function replace(t) {
    text = t;
    setAnswer(t);
  }

  function done(info) {
    stepEls.forEach((s) => { s.className = "step done"; s.firstChild.replaceChildren(icon("check")); });
    setTimeout(() => steps.remove(), 400);
    const final = info?.answer ?? payload?.answer ?? text;
    if (payload) payload.answer = final;
    if (payload) payload.source = info?.source || payload.source;
    setAnswer(final);
    el.setAttribute("aria-busy", "false");
    const foot = h("div", { class: "ai-foot" },
      h("button", { class: "icon-btn", type: "button", title: "Copy answer", "aria-label": "Copy answer", onclick: async () => { await copyText(plainText(final)); opts.toast?.("Answer copied"); } }, icon("copy")),
      h("button", { class: "icon-btn", type: "button", title: "Ask again", "aria-label": "Ask again", onclick: () => opts.onRetry?.() }, icon("retry")),
      payload && payload.status !== "info" && payload.status !== "out_of_scope" && payload.status !== "unknown" ? sourceChip(payload.source) : null,
      info?.elapsed_ms !== undefined ? h("span", { class: "meta" }, `${(info.elapsed_ms / 1000).toFixed(2)} s`) : null);
    body.append(foot);
  }

  function error(message) {
    steps.remove();
    answer.className = "answer";
    answer.replaceChildren(h("div", { class: "error-card", role: "alert" }, message || "Something went wrong."));
    el.setAttribute("aria-busy", "false");
    body.append(h("div", { class: "ai-foot" }, h("button", { class: "btn btn-ghost", type: "button", onclick: () => opts.onRetry?.() }, icon("retry"), "Try again")));
  }

  /** Re-render a finished answer from history (no animation, no steps). */
  function restore(p) {
    steps.remove();
    result(p, true); // history: final numbers straight away, no count-up
    done({ answer: p.answer, source: p.source, elapsed_ms: p.elapsed_ms });
  }

  return { el, stage, result, delta, replace, done, error, restore, get payload() { return payload; } };
}
