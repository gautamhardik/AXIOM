// Pinned board: a drawer of saved answers that can be re-run against the database.

import { api } from "./api.js";
import { destroyWithin, renderChart } from "./charts.js";
import { $, h, icon, relTime, trapFocus } from "./util.js";

function kpiNodes(kpis) {
  return (kpis || []).slice(0, 3).map((k) => h("div", {}, h("b", {}, k.display), k.label));
}

export function createBoard({ toast, onAsk }) {
  const drawer = $("#board");
  const grid = $("#board-grid");
  const scrim = $("#scrim");
  const count = $("#board-count");
  let pins = [];
  let lastFocus = null;
  let loadFailed = false;
  let closeTimer = null;

  function setCount() {
    count.textContent = String(pins.length);
    count.hidden = pins.length === 0;
    $("#board-sub").textContent = pins.length ? `${pins.length} pinned answer${pins.length === 1 ? "" : "s"}, re-run on demand.` : "Pinned answers, re-run on demand.";
  }

  function card(pin) {
    const p = pin.payload || {};
    const canvas = h("canvas", { role: "img", "aria-label": `${pin.title} chart` });
    const diff = h("div", { class: "pin-diff", hidden: true });
    const refresh = async () => {
      btnRefresh.disabled = true;
      try {
        const r = await api.refreshPin(pin.id);
        pin.payload = r.payload;
        if (p.chart && r.payload?.chart) renderChart(canvas, r.payload.chart, { compact: true });
        if (kpis) kpis.replaceChildren(...kpiNodes(r.payload?.kpis));
        diff.hidden = false;
        diff.textContent = r.changes.length ? `${r.changes.length} value(s) changed by 5% or more since the last run.` : "Re-ran just now: no changes.";
        stamp.textContent = "updated just now";
      } catch (e) {
        toast(e.message, true);
      } finally {
        btnRefresh.disabled = false;
      }
    };
    const btnRefresh = h("button", { class: "icon-btn", type: "button", title: "Re-run", "aria-label": `Re-run ${pin.title}`, onclick: refresh }, icon("refresh"));
    const stamp = h("span", {}, `updated ${relTime(pin.updated_at * 1000)}`);
    const kpis = (p.kpis || []).length ? h("div", { class: "pin-kpis" }, kpiNodes(p.kpis)) : null;
    const el = h("article", { class: "pin" },
      h("div", { class: "pin-head" },
        h("div", { style: "flex:1;min-width:0" }, h("div", { class: "pin-title" }, pin.title), h("div", { class: "pin-q" }, `“${pin.question}”`))),
      p.chart ? h("div", { class: "pin-chart" }, canvas) : null,
      kpis,
      diff,
      h("div", { class: "pin-foot" }, stamp, h("span", { class: "spacer" }),
        h("button", { class: "icon-btn", type: "button", title: "Ask again in chat", "aria-label": `Ask “${pin.question}” again`, onclick: () => { close(); onAsk(pin.question); } }, icon("arrow-right")),
        btnRefresh,
        h("button", { class: "icon-btn", type: "button", title: "Remove", "aria-label": `Remove ${pin.title}`, onclick: async () => {
          try {
            await api.deletePin(pin.id);
          } catch (e) {
            toast(e.message || "Could not remove the pin.", true);
            return;
          }
          pins = pins.filter((x) => x.id !== pin.id);
          destroyWithin(el);
          el.remove();
          setCount();
          if (!pins.length) draw();
          drawer.focus(); // the focused button is gone; keep focus inside the drawer
        } }, icon("trash"))));
    el.refresh = refresh;
    if (p.chart) requestAnimationFrame(() => { if (canvas.isConnected) renderChart(canvas, p.chart, { compact: true }); });
    return el;
  }

  function draw() {
    destroyWithin(grid);
    grid.replaceChildren();
    if (loadFailed) {
      grid.append(h("div", { class: "board-empty" }, h("div", {}, h("div", { class: "big" }, "Couldn't load the board"),
        h("p", {}, "The server did not answer. Check that it is running, then reopen the board."))));
      return;
    }
    if (!pins.length) {
      grid.append(h("div", { class: "board-empty" }, h("div", {}, h("div", { class: "big" }, "Nothing pinned yet"),
        h("p", {}, "Use the pin button on any chart to keep it here. Pins live on this server, tied to this browser."))));
      return;
    }
    grid.append(...pins.map(card));
  }

  async function load() {
    try {
      pins = (await api.pins()).pins || [];
      loadFailed = false;
    } catch {
      pins = [];
      loadFailed = true;
    }
    setCount();
    if (drawer.classList.contains("open")) draw();
  }

  function open() {
    clearTimeout(closeTimer);
    lastFocus = document.activeElement;
    if (loadFailed) load();
    drawer.classList.add("open");
    drawer.setAttribute("aria-hidden", "false");
    scrim.hidden = false;
    draw();
    drawer.focus();
  }

  function close() {
    if (!drawer.classList.contains("open")) return;
    drawer.classList.remove("open");
    drawer.setAttribute("aria-hidden", "true");
    if (!document.querySelector("#sidebar.open")) scrim.hidden = true;
    closeTimer = setTimeout(() => destroyWithin(grid), 450);
    lastFocus?.focus?.();
  }

  async function pin(payload) {
    try {
      const r = await api.pin({ question: payload.question, title: payload.title || payload.question, plan: payload.plan });
      toast(r.created ? "Pinned to board" : "Already on the board, updated");
      await load();
      return true;
    } catch (e) {
      toast(e.message, true);
      return false;
    }
  }

  $("#board-close").addEventListener("click", close);
  scrim.addEventListener("click", close);
  $("#board-refresh").addEventListener("click", async (e) => {
    const btn = e.currentTarget;
    if (btn.disabled) return;
    btn.disabled = true; btn.classList.add("working");
    try {
      for (const el of grid.querySelectorAll(".pin")) await el.refresh?.();
    } finally {
      btn.disabled = false; btn.classList.remove("working");
    }
  });
  $("#board-clear").addEventListener("click", async () => {
    if (!pins.length || !confirm("Remove all pinned answers?")) return;
    await api.clearPins();
    pins = [];
    setCount();
    draw();
  });
  drawer.addEventListener("keydown", (e) => {
    if (e.key === "Escape") { e.stopPropagation(); close(); }
    trapFocus(drawer, e);
  });

  return { open, close, load, pin, get isOpen() { return drawer.classList.contains("open"); } };
}
