// A deliberately small Markdown renderer for answer text.
// It builds DOM nodes (never innerHTML), so model or database text can't inject markup.
// Supported: paragraphs, "- " bullet lists, "1." numbered lists, # headings, **bold**, *italic*, `code`.

import { h } from "./util.js";

function inline(text) {
  const out = [];
  const re = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*\s][^*]*\*)/g;
  let last = 0;
  let m;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(document.createTextNode(text.slice(last, m.index)));
    const tok = m[0];
    if (tok.startsWith("**")) out.push(h("strong", {}, tok.slice(2, -2)));
    else if (tok.startsWith("`")) out.push(h("code", {}, tok.slice(1, -1)));
    else out.push(h("em", {}, tok.slice(1, -1)));
    last = m.index + tok.length;
  }
  if (last < text.length) out.push(document.createTextNode(text.slice(last)));
  return out;
}

const BULLET = /^\s*[-*•]\s+/;
const NUMBERED = /^\s*\d{1,3}[.)]\s+/;
const HEADING = /^\s*#{1,4}\s+/;

export function renderMarkdown(text) {
  const frag = document.createDocumentFragment();
  const blocks = String(text || "").replace(/\r/g, "").split(/\n{2,}/);
  for (const block of blocks) {
    let lines = block.split("\n").filter((l) => l.trim() !== "");
    // A heading line starts its own block (rendered small: answers are short).
    while (lines.length && HEADING.test(lines[0])) {
      frag.append(h("p", { class: "md-h" }, h("strong", {}, inline(lines[0].replace(HEADING, "")))));
      lines = lines.slice(1);
    }
    if (!lines.length) continue;
    if (lines.every((l) => BULLET.test(l))) {
      frag.append(h("ul", {}, lines.map((l) => h("li", {}, inline(l.replace(BULLET, ""))))));
    } else if (lines.every((l) => NUMBERED.test(l))) {
      frag.append(h("ol", {}, lines.map((l) => h("li", {}, inline(l.replace(NUMBERED, ""))))));
    } else {
      const p = h("p");
      lines.forEach((l, i) => {
        if (i) p.append(h("br"));
        if (BULLET.test(l)) p.append("• ");
        p.append(...inline(l.replace(BULLET, "").replace(HEADING, "")));
      });
      frag.append(p);
    }
  }
  return frag;
}

export function plainText(text) {
  return String(text || "").replace(/^\s*#{1,4}\s+/gm, "").replace(/\*\*|`/g, "").replace(/(^|\s)\*([^*]+)\*/g, "$1$2");
}
