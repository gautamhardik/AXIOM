// ⌘K command menu: actions, suggested questions, recent questions, or ask anything typed.

import { $, h, icon, trapFocus } from "./util.js";

export function createPalette({ actions, questions, recent, onAsk }) {
  const backdrop = $("#palette");
  const input = $("#palette-input");
  const list = $("#palette-list");
  let items = [];
  let index = 0;
  let lastFocus = null;

  function build(q) {
    const term = q.trim().toLowerCase();
    const match = (s) => !term || s.toLowerCase().includes(term);
    const groups = [];
    if (term) groups.push(["Ask", [{ label: `Ask: “${q.trim()}”`, icon: "arrow-right", run: () => onAsk(q.trim()) }]]);
    groups.push(["Actions", actions().filter((a) => match(a.label))]);
    const suggested = questions().filter((s) => match(s.label) || match(s.query)).slice(0, 6);
    const seen = new Set(suggested.map((s) => s.query.trim().toLowerCase()));
    groups.push(["Suggested questions", suggested.map((s) => ({ label: s.query, icon: "spark", run: () => onAsk(s.query) }))]);
    // a recent question that is also a suggestion is listed once
    groups.push(["Recent", recent().filter((r) => match(r) && !seen.has(r.trim().toLowerCase())).slice(0, 5).map((r) => ({ label: r, icon: "retry", run: () => onAsk(r) }))]);
    items = [];
    list.replaceChildren();
    for (const [name, group] of groups) {
      if (!group.length) continue;
      list.append(h("li", { class: "pal-group", role: "presentation" }, name));
      for (const it of group) {
        const i = items.length;
        const li = h("li", { class: "pal-item", role: "option", id: `pal-${i}`, "aria-selected": "false" }, icon(it.icon || "arrow-right"), h("span", {}, it.label), it.kbd ? h("kbd", { class: "kbd" }, it.kbd) : null);
        li.addEventListener("mousemove", () => select(i));
        li.addEventListener("click", () => { close(); it.run(); });
        list.append(li);
        items.push({ ...it, el: li });
      }
    }
    select(0);
  }

  function select(i) {
    if (!items.length) return;
    index = (i + items.length) % items.length;
    items.forEach((it, j) => it.el.setAttribute("aria-selected", String(j === index)));
    input.setAttribute("aria-activedescendant", `pal-${index}`);
    items[index].el.scrollIntoView({ block: "nearest" });
  }

  function open() {
    lastFocus = document.activeElement;
    backdrop.hidden = false;
    input.setAttribute("aria-expanded", "true");
    input.value = "";
    build("");
    input.focus();
  }

  function close() {
    if (backdrop.hidden) return;
    backdrop.hidden = true;
    input.setAttribute("aria-expanded", "false");
    lastFocus?.focus?.();
  }

  input.addEventListener("input", () => build(input.value));
  input.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown") { e.preventDefault(); select(index + 1); }
    else if (e.key === "ArrowUp") { e.preventDefault(); select(index - 1); }
    else if (e.key === "Enter") { e.preventDefault(); const it = items[index]; close(); it?.run(); }
    else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(); }
  });
  backdrop.addEventListener("keydown", (e) => trapFocus(backdrop, e));
  backdrop.addEventListener("mousedown", (e) => { if (e.target === backdrop) close(); });

  return { open, close, get isOpen() { return !backdrop.hidden; } };
}
