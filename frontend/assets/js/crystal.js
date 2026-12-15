// Start-screen 3D element: a small cluster of ice crystals (three.js).
// Hexagonal prisms with pointed ends, flat facets, a cool fresnel rim and slow internal light.
// Turns slowly, follows the pointer a little, floats; drawn once (no motion) when reduced motion is preferred.

import { prefersReducedMotion } from "./util.js";

let stopFn = null;
let wanted = false;

const VERT = `
varying vec3 vView; varying vec3 vLocal;
void main() {
  vLocal = position;
  vec4 mv = viewMatrix * modelMatrix * vec4(position, 1.);
  vView = mv.xyz;
  gl_Position = projectionMatrix * mv;
}`;

const FRAG = `
uniform float t; uniform vec3 deep; uniform vec3 ice; uniform vec3 rim; uniform float alpha;
varying vec3 vView; varying vec3 vLocal;
void main() {
  vec3 n = normalize(cross(dFdx(vView), dFdy(vView)));      // flat facet normal
  vec3 v = normalize(-vView);
  float facing = abs(dot(n, v));
  float fres = pow(1. - facing, 2.4);
  // light moving through the ice: soft bands along the crystal's length
  float band = .5 + .5 * sin(vLocal.y * 5. + vLocal.x * 3. - t * .9);
  vec3 col = mix(deep, ice, smoothstep(.15, 1., facing) * .75 + band * .18);
  col = mix(col, rim, fres * .9);
  vec3 l = normalize(vec3(-.4, .9, .6));
  float spec = pow(max(dot(reflect(-l, n), v), 0.), 28.);
  col += spec * .55;
  gl_FragColor = vec4(col, alpha * (.78 + .22 * fres));
}`;

const PALETTE = {
  light: { deep: "#0e7f86", ice: "#e9fbfb", rim: "#a5f3fc", alpha: 0.95, glow: "rgba(45, 212, 191, .28)" },
  dark: { deep: "#0a3f45", ice: "#8fe3e6", rim: "#d6fbff", alpha: 0.92, glow: "rgba(95, 212, 216, .35)" },
};

// an irregular geode-like cluster: one tall point leaning slightly, others fanning out at different heights
const PARTS = [
  { h: 2.2, r: 0.34, x: 0.05, y: 0.12, z: 0, rz: -0.12, rx: 0.05 },
  { h: 1.5, r: 0.27, x: -0.5, y: -0.12, z: 0.25, rz: 0.62, rx: 0.2 },
  { h: 1.75, r: 0.29, x: 0.45, y: -0.02, z: -0.3, rz: -0.48, rx: -0.25 },
  { h: 1.05, r: 0.2, x: -0.18, y: -0.42, z: -0.45, rz: 0.25, rx: -0.6 },
  { h: 0.85, r: 0.17, x: 0.62, y: -0.48, z: 0.35, rz: -1.05, rx: 0.35 },
  { h: 0.7, r: 0.15, x: -0.78, y: -0.5, z: -0.1, rz: 1.1, rx: -0.2 },
];

function crystalGeometry(THREE, height, radius) {
  // profile of a quartz point: short pointed base, hexagonal body, longer pointed tip
  const pts = [
    new THREE.Vector2(0, -height * 0.5),
    new THREE.Vector2(radius, -height * 0.32),
    new THREE.Vector2(radius, height * 0.22),
    new THREE.Vector2(0, height * 0.5),
  ];
  return new THREE.LatheGeometry(pts, 6);
}

export async function startCrystal(canvas) {
  wanted = true;
  if (stopFn || !canvas) return;
  stopFn = () => {}; // claim the slot while loading
  let THREE;
  let renderer;
  try {
    THREE = await import("/assets/vendor/three.module.min.js");
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "low-power" });
  } catch {
    stopFn = null; // decorative: no WebGL, no crystal
    return;
  }
  if (!wanted) { renderer.dispose(); stopFn = null; return; } // the start screen closed while loading
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(30, 1, 0.1, 50);
  camera.position.set(0, 0.15, 5.6);

  const theme = () => PALETTE[document.documentElement.dataset.theme === "dark" ? "dark" : "light"];
  const uniforms = {
    t: { value: 0 },
    deep: { value: new THREE.Color(theme().deep) }, ice: { value: new THREE.Color(theme().ice) }, rim: { value: new THREE.Color(theme().rim) },
    alpha: { value: theme().alpha },
  };
  const mat = new THREE.ShaderMaterial({ uniforms, vertexShader: VERT, fragmentShader: FRAG, transparent: true, side: THREE.DoubleSide });

  const cluster = new THREE.Group();
  const geos = PARTS.map((p) => {
    const g = crystalGeometry(THREE, p.h, p.r);
    const m = new THREE.Mesh(g, mat);
    m.position.set(p.x, p.y, p.z);
    m.rotation.set(p.rx, Math.random() * Math.PI, p.rz);
    cluster.add(m);
    return g;
  });
  scene.add(cluster);

  const glowEl = canvas.parentElement;
  const applyTheme = () => {
    const th = theme();
    uniforms.deep.value.set(th.deep); uniforms.ice.value.set(th.ice); uniforms.rim.value.set(th.rim); uniforms.alpha.value = th.alpha;
    glowEl?.style.setProperty("--crystal-glow", th.glow);
    renderer.render(scene, camera);
  };
  const resize = () => {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  };

  const target = { x: 0, y: 0 };
  const onMove = (e) => { target.x = e.clientX / window.innerWidth - 0.5; target.y = e.clientY / window.innerHeight - 0.5; };
  const still = prefersReducedMotion();
  const t0 = performance.now();
  let rx = 0, ry = 0;
  const frame = (now) => {
    const t = (now - t0) / 1000;
    uniforms.t.value = t;
    ry += (target.x * 0.6 - ry) * 0.05;
    rx += (target.y * 0.35 - rx) * 0.05;
    cluster.rotation.y = t * 0.25 + ry;
    cluster.rotation.x = rx;
    cluster.position.y = Math.sin(t * 0.9) * 0.06;
    renderer.render(scene, camera);
  };

  resize();
  applyTheme();
  const ro = new ResizeObserver(resize);
  ro.observe(canvas);
  const themeObs = new MutationObserver(applyTheme);
  themeObs.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  if (still) { cluster.rotation.set(0.1, 0.6, 0); renderer.render(scene, camera); }
  else { window.addEventListener("pointermove", onMove, { passive: true }); renderer.setAnimationLoop(frame); }
  requestAnimationFrame(() => canvas.classList.add("ready"));

  stopFn = () => {
    renderer.setAnimationLoop(null);
    ro.disconnect(); themeObs.disconnect();
    window.removeEventListener("pointermove", onMove);
    geos.forEach((g) => g.dispose()); mat.dispose(); renderer.dispose();
    canvas.classList.remove("ready");
    stopFn = null;
  };
}

export function stopCrystal() {
  wanted = false;
  stopFn?.();
}
