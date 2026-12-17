// Start-screen 3D element: the "year ring". Every delivered order from Jan 2017 to Aug 2018, one bar per month
// around a ring, bar height = that month's orders (from /api/info "trends", computed by SQL on the server).
// Motion only says something about the data:
//   - on open, the months rise one after another in time order (the business growing);
//   - while a question is typed, or an example card is pointed at, the months it covers light up and turn to the front,
//     with their total;
//   - pointing at a bar shows that month's figure.
// Nothing moves otherwise: the loop stops once the scene has settled. One still frame under reduced motion.

import { prefersReducedMotion } from "./util.js";

const PALETTE = {
  light: { lo: "#86cfd1", hi: "#0e7f86", peak: "#063f45", sel: "#0a5c63", edge: "#ffffff", edgeA: 0.7, ring: "#0e7f86", sky: "#ffffff", ground: "#9fd3d5", hemi: 1.9, key: 1.4, rimc: "#a5f3fc" },
  dark: { lo: "#14555b", hi: "#5fd4d8", peak: "#d6fbff", sel: "#a5f3fc", edge: "#a5f3fc", edgeA: 0.35, ring: "#5fd4d8", sky: "#bff4f6", ground: "#06171c", hemi: 1.4, key: 1.6, rimc: "#5fd4d8" },
};
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const MONTH_RE = /\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b(?:\s+(?:of\s+)?(\d{4}))?/gi;
const nf = new Intl.NumberFormat("en-US");

const R = 2.1;
const SPAN = Math.PI * 2 * 0.86;
const A0 = Math.PI * 0.57;

let data = null; // { months: ["2017-01", ...], orders: [...] }
let state = null; // live scene, see startRing
let wanted = null; // canvas the start screen wants a ring on

const label = (m) => `${MONTHS[Number(m.slice(5, 7)) - 1]} ${m.slice(0, 4)}`;

/** Which of the ring's months a piece of text talks about (years, month names, quarters, Black Friday). */
export function monthsIn(text, months) {
  const t = String(text || "").toLowerCase();
  const hit = new Set();
  const add = (pred) => months.forEach((m, i) => { if (pred(m)) hit.add(i); });
  for (const q of t.matchAll(/\bq([1-4])\s*(?:of\s+)?(\d{4})\b/g)) {
    const lo = (Number(q[1]) - 1) * 3 + 1;
    add((m) => m.startsWith(q[2]) && Number(m.slice(5)) >= lo && Number(m.slice(5)) < lo + 3);
  }
  let named = false;
  for (const mm of t.matchAll(MONTH_RE)) {
    named = true;
    const n = MONTHS.findIndex((x) => mm[1].startsWith(x.toLowerCase())) + 1;
    add((m) => Number(m.slice(5)) === n && (!mm[2] || m.startsWith(mm[2])));
  }
  if (/black friday/.test(t)) { add((m) => m === "2017-11"); named = true; }
  if (!hit.size && !named) for (const y of t.matchAll(/\b(20\d\d)\b/g)) add((m) => m.startsWith(y[1]));
  return [...hit].sort((a, b) => a - b);
}

/** Give the ring its numbers (from /api/info). Starts drawing if the start screen is already waiting. */
export function setRingData(trends) {
  if (!trends?.months?.length || !Array.isArray(trends.orders)) return;
  data = { months: trends.months, orders: trends.orders };
  if (wanted && !state) startRing(wanted);
}

/** Light up the months a question covers (empty text: back to the whole ring). */
export function previewRing(text) {
  state?.select(data ? monthsIn(text, data.months) : []);
}

export function stopRing() {
  wanted = null;
  state?.stop();
}

export async function startRing(canvas) {
  wanted = canvas;
  if (state || !canvas || !data) return;
  const wrap = canvas.parentElement;
  state = { stop() {}, select() {} }; // claim the slot while three.js loads
  let THREE, renderer;
  try {
    THREE = await import("/assets/vendor/three.module.min.js");
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "low-power", failIfMajorPerformanceCaveat: true });
  } catch {
    state = null; // decorative fallback: the caption below still describes the data
    wrap.classList.add("no-3d");
    return;
  }
  if (wanted !== canvas) { renderer.dispose(); state = null; return; }

  const still = prefersReducedMotion();
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  const scene = new THREE.Scene();
  const cam = new THREE.PerspectiveCamera(28, 1, 0.1, 100);
  const theme = () => PALETTE[document.documentElement.dataset.theme === "dark" ? "dark" : "light"];
  const hemi = new THREE.HemisphereLight("#fff", "#000", 1);
  const key = new THREE.DirectionalLight("#ffffff", 1); key.position.set(-4, 7, 5);
  const rim = new THREE.DirectionalLight("#fff", 0.8); rim.position.set(5, 2, -4);
  scene.add(hemi, key, rim);

  const { months, orders } = data;
  const max = Math.max(...orders);
  const peak = orders.indexOf(max);
  const group = new THREE.Group();
  scene.add(group);
  const geo = new THREE.BoxGeometry(0.34, 1, 0.34);
  geo.translate(0, 0.5, 0); // grows from the floor when scaled
  const edgeGeo = new THREE.EdgesGeometry(geo);
  const bars = orders.map((n, i) => {
    const a = A0 + (i / (months.length - 1)) * SPAN;
    const mat = new THREE.MeshStandardMaterial({ roughness: 0.35, metalness: 0.05, transparent: true });
    const mesh = new THREE.Mesh(geo, mat);
    const lines = new THREE.LineSegments(edgeGeo, new THREE.LineBasicMaterial({ transparent: true }));
    const h = 0.08 + 2.0 * (n / max);
    for (const o of [mesh, lines]) { o.position.set(Math.cos(a) * R, 0, Math.sin(a) * R); o.rotation.y = -a; o.scale.y = 0.0001; }
    mesh.userData.i = i;
    group.add(mesh, lines);
    return { mesh, lines, a, h, t: n / max, grow: still ? 1 : 0, lit: 0, dim: 0, hover: 0 };
  });
  const ringMat = new THREE.MeshBasicMaterial({ transparent: true, opacity: 0.5 });
  const ring = new THREE.Mesh(new THREE.TorusGeometry(R, 0.012, 8, 160), ringMat);
  ring.rotation.x = Math.PI / 2;
  group.add(ring);

  // labels: small pills positioned where their bar's top lands on screen
  const pill = (cls) => { const el = document.createElement("span"); el.className = `ring-pill ${cls}`; el.hidden = true; wrap.append(el); return el; };
  const pills = { peak: pill("strong"), first: pill(""), last: pill(""), focus: pill("strong") };
  const caption = wrap.querySelector(".ring-cap");
  const total = orders.reduce((a, b) => a + b, 0);
  wrap.setAttribute("role", "img");
  wrap.setAttribute("aria-label", `Delivered orders per month, ${label(months[0])} to ${label(months.at(-1))}: ${nf.format(total)} in total, highest in ${label(months[peak])} with ${nf.format(max)}.`);
  if (caption) caption.textContent = `Delivered orders per month, ${label(months[0])} to ${label(months.at(-1))}`;

  let W = 1, H = 1;
  const resize = () => {
    W = canvas.clientWidth; H = canvas.clientHeight;
    if (!W || !H) return;
    renderer.setSize(W, H, false);
    cam.aspect = W / H;
    cam.updateProjectionMatrix();
    kick();
  };

  const applyTheme = () => {
    const p = theme();
    hemi.color.set(p.sky); hemi.groundColor.set(p.ground); hemi.intensity = p.hemi;
    key.intensity = p.key; rim.color.set(p.rimc);
    ringMat.color.set(p.ring);
    kick();
  };

  // what the scene is easing towards
  let selected = [];
  let hoverI = -1;
  let turn = 0, turnTarget = 0;
  const target = { x: 0, y: 0 }, look = { x: 0, y: 0 };
  const lo = new THREE.Color(), hi = new THREE.Color(), tmp = new THREE.Color();

  const place = (el, i, text) => {
    const b = bars[i];
    const v = new THREE.Vector3(Math.cos(b.a) * R, b.h * b.grow + 0.14, Math.sin(b.a) * R).applyMatrix4(group.matrixWorld).project(cam);
    el.textContent = text;
    el.style.transform = `translate(${((v.x * 0.5 + 0.5) * W).toFixed(1)}px, ${((-v.y * 0.5 + 0.5) * H).toFixed(1)}px) translate(-50%, -100%)`;
    el.hidden = false;
  };

  const draw = () => {
    const p = theme();
    lo.set(p.lo); hi.set(p.hi);
    for (const [i, b] of bars.entries()) {
      const s = Math.max(0.0001, b.h * b.grow);
      b.mesh.scale.y = s; b.lines.scale.y = s;
      tmp.copy(lo).lerp(hi, b.t);
      if (i === peak) tmp.lerp(new THREE.Color(p.peak), 1 - Math.max(b.dim, 0));
      tmp.lerp(new THREE.Color(p.sel), Math.max(b.lit, b.hover));
      b.mesh.material.color.copy(tmp);
      b.mesh.material.emissive.copy(tmp);
      b.mesh.material.emissiveIntensity = 0.04 + 0.22 * Math.max(b.lit, b.hover);
      b.mesh.material.opacity = 0.96 - 0.62 * b.dim;
      b.lines.material.color.set(p.edge);
      b.lines.material.opacity = p.edgeA * (1 - 0.7 * b.dim);
    }
    group.rotation.y = turn + look.x * 0.18;
    cam.position.set(0, 5.6 - look.y * 0.5, 9.6);
    cam.lookAt(0, 0.75, 0);
    group.updateMatrixWorld(true);
    renderer.render(scene, cam);

    // labels: the month under the pointer, else the selection's total, else peak / first / last
    const grown = bars.every((b) => b.grow > 0.98);
    Object.values(pills).forEach((el) => { el.hidden = true; });
    if (!grown) return;
    if (hoverI >= 0) place(pills.focus, hoverI, `${label(months[hoverI])} · ${nf.format(orders[hoverI])} orders`);
    else if (selected.length) {
      const sum = selected.reduce((a, i) => a + orders[i], 0);
      const top = selected.reduce((a, i) => (orders[i] > orders[a] ? i : a), selected[0]);
      const span = selected.length === 1 ? label(months[selected[0]]) : `${label(months[selected[0]])} to ${label(months[selected.at(-1)])}`;
      place(pills.focus, top, `${span} · ${nf.format(sum)} orders`);
    } else {
      place(pills.peak, peak, `${label(months[peak])} · ${nf.format(max)} orders, the peak`);
      place(pills.first, 0, label(months[0]));
      place(pills.last, bars.length - 1, label(months.at(-1)));
    }
  };

  // run frames only while something is still moving
  let running = false, quiet = 0;
  const t0 = performance.now();
  const ease = (v, to, k) => { const n = v + (to - v) * k; return Math.abs(to - n) < 0.002 ? to : n; };
  const step = () => {
    if (!running) return;
    const t = (performance.now() - t0) / 1000;
    let moving = false;
    for (const [i, b] of bars.entries()) {
      // months rise in time order: Jan 2017 first, Aug 2018 last
      const g = Math.min(1, Math.max(0, (t - 0.15 - i * 0.06) / 0.55));
      const gv = 1 - Math.pow(1 - g, 3);
      if (gv !== b.grow) b.grow = gv;
      if (b.grow < 1) moving = true; // still rising (or waiting for its turn)
      const on = selected.includes(i);
      const nl = ease(b.lit, on ? 1 : 0, 0.18), nd = ease(b.dim, selected.length && !on ? 1 : 0, 0.18), nh = ease(b.hover, i === hoverI ? 1 : 0, 0.3);
      if (nl !== b.lit || nd !== b.dim || nh !== b.hover) moving = true;
      b.lit = nl; b.dim = nd; b.hover = nh;
    }
    const nt = ease(turn, turnTarget, 0.08);
    const lx = ease(look.x, target.x, 0.08), ly = ease(look.y, target.y, 0.08);
    if (nt !== turn || lx !== look.x || ly !== look.y) moving = true;
    turn = nt; look.x = lx; look.y = ly;
    draw();
    quiet = moving ? 0 : quiet + 1;
    if (quiet > 4) { running = false; return; }
    requestAnimationFrame(step);
  };
  const kick = () => {
    if (still) { draw(); return; }
    quiet = 0;
    if (!running && !document.hidden) { running = true; requestAnimationFrame(step); }
  };

  // the selected months turn to the front (the shortest way round)
  const select = (idx) => {
    const same = idx.length === selected.length && idx.every((x, k) => x === selected[k]);
    if (same) return;
    selected = idx;
    if (idx.length) {
      const mid = (bars[idx[0]].a + bars[idx.at(-1)].a) / 2;
      let want = mid - Math.PI / 2;
      want += Math.round((turn - want) / (Math.PI * 2)) * Math.PI * 2;
      turnTarget = want;
    } else turnTarget = 0;
    if (still) { turn = turnTarget; bars.forEach((b, i) => { b.lit = idx.includes(i) ? 1 : 0; b.dim = idx.length && !idx.includes(i) ? 1 : 0; }); }
    kick();
  };

  // pointing at a bar shows its month
  const ray = new THREE.Raycaster();
  const ndc = new THREE.Vector2();
  const onPoint = (e) => {
    const r = canvas.getBoundingClientRect();
    ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(ndc, cam);
    const hit = ray.intersectObjects(bars.map((b) => b.mesh))[0];
    const i = hit ? hit.object.userData.i : -1;
    canvas.style.cursor = i >= 0 ? "default" : "";
    if (i !== hoverI) { hoverI = i; if (still) bars.forEach((b, k) => { b.hover = k === i ? 1 : 0; }); kick(); }
  };
  const onLeave = () => { if (hoverI !== -1) { hoverI = -1; if (still) bars.forEach((b) => { b.hover = 0; }); kick(); } };
  // a small lean towards the pointer, so the ring reads as an object in space
  const onMove = (e) => {
    if (still) return;
    target.x = e.clientX / window.innerWidth - 0.5;
    target.y = e.clientY / window.innerHeight - 0.5;
    kick();
  };

  const ro = new ResizeObserver(resize);
  ro.observe(canvas);
  const themeObs = new MutationObserver(applyTheme);
  themeObs.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  const onLost = (e) => { e.preventDefault(); running = false; };
  const onRestored = () => kick();
  const onVis = () => { if (!document.hidden) kick(); };
  canvas.addEventListener("webglcontextlost", onLost);
  canvas.addEventListener("webglcontextrestored", onRestored);
  canvas.addEventListener("pointermove", onPoint);
  canvas.addEventListener("pointerleave", onLeave);
  window.addEventListener("pointermove", onMove, { passive: true });
  document.addEventListener("visibilitychange", onVis);

  state = {
    select,
    stop() {
      running = false;
      ro.disconnect(); themeObs.disconnect();
      canvas.removeEventListener("webglcontextlost", onLost);
      canvas.removeEventListener("webglcontextrestored", onRestored);
      canvas.removeEventListener("pointermove", onPoint);
      canvas.removeEventListener("pointerleave", onLeave);
      window.removeEventListener("pointermove", onMove);
      document.removeEventListener("visibilitychange", onVis);
      Object.values(pills).forEach((el) => el.remove());
      bars.forEach((b) => { b.mesh.material.dispose(); b.lines.material.dispose(); });
      geo.dispose(); edgeGeo.dispose(); ring.geometry.dispose(); ringMat.dispose(); renderer.dispose();
      canvas.classList.remove("ready");
      state = null;
    },
  };
  resize();
  applyTheme();
  requestAnimationFrame(() => canvas.classList.add("ready"));
}
