// App background: "glacier" shader drawn with three.js behind the whole interface.
// Clear-water light lines over an icy wash, with faint marble veins. Drawn at reduced resolution and ~30 fps,
// paused in background tabs, and drawn once (no motion) when the user prefers reduced motion.

import { prefersReducedMotion } from "./util.js";

const THEMES = {
  // "Mist": a soft two-tone wash (light top-left, deeper bottom-right) so the white light reads, quiet veins, small glow
  light: { cols: ["#d6ebeb", "#bcdfdf", "#a2d1d1", "#eef9f9", "#ffffff"], lines: 0.9, veins: 0.1, glow: 0.3 },
  dark: { cols: ["#06171c", "#0b2a31", "#1f565c", "#0f3a40", "#5fd4d8"], lines: 0.32, veins: 0.18, glow: 0.22 },
};

const NOISE = `
vec3 mod289(vec3 x){return x-floor(x*(1./289.))*289.;}vec4 mod289(vec4 x){return x-floor(x*(1./289.))*289.;}
vec4 permute(vec4 x){return mod289(((x*34.)+1.)*x);}vec4 taylorInvSqrt(vec4 r){return 1.79284291400159-.85373472095314*r;}
float snoise(vec3 v){const vec2 C=vec2(1./6.,1./3.);const vec4 D=vec4(0.,.5,1.,2.);vec3 i=floor(v+dot(v,C.yyy));vec3 x0=v-i+dot(i,C.xxx);
vec3 g=step(x0.yzx,x0.xyz);vec3 l=1.-g;vec3 i1=min(g.xyz,l.zxy);vec3 i2=max(g.xyz,l.zxy);vec3 x1=x0-i1+C.xxx;vec3 x2=x0-i2+C.yyy;vec3 x3=x0-D.yyy;
i=mod289(i);vec4 p=permute(permute(permute(i.z+vec4(0.,i1.z,i2.z,1.))+i.y+vec4(0.,i1.y,i2.y,1.))+i.x+vec4(0.,i1.x,i2.x,1.));
float n_=.142857142857;vec3 ns=n_*D.wyz-D.xzx;vec4 j=p-49.*floor(p*ns.z*ns.z);vec4 x_=floor(j*ns.z);vec4 y_=floor(j-7.*x_);
vec4 x=x_*ns.x+ns.yyyy;vec4 y=y_*ns.x+ns.yyyy;vec4 h=1.-abs(x)-abs(y);vec4 b0=vec4(x.xy,y.xy);vec4 b1=vec4(x.zw,y.zw);
vec4 s0=floor(b0)*2.+1.;vec4 s1=floor(b1)*2.+1.;vec4 sh=-step(h,vec4(0.));vec4 a0=b0.xzyw+s0.xzyw*sh.xxyy;vec4 a1=b1.xzyw+s1.xzyw*sh.zzww;
vec3 p0=vec3(a0.xy,h.x);vec3 p1=vec3(a0.zw,h.y);vec3 p2=vec3(a1.xy,h.z);vec3 p3=vec3(a1.zw,h.w);
vec4 norm=taylorInvSqrt(vec4(dot(p0,p0),dot(p1,p1),dot(p2,p2),dot(p3,p3)));p0*=norm.x;p1*=norm.y;p2*=norm.z;p3*=norm.w;
vec4 m=max(.6-vec4(dot(x0,x0),dot(x1,x1),dot(x2,x2),dot(x3,x3)),0.);m=m*m;
return 42.*dot(m*m,vec4(dot(p0,x0),dot(p1,x1),dot(p2,x2),dot(p3,x3)));}`;

const FRAGMENT = NOISE + `
uniform float t; uniform vec2 r; uniform vec2 m; uniform vec3 c[5]; uniform float uLines; uniform float uVeins; uniform float uGlow; uniform vec3 uTint; uniform vec3 uGlowCol;
varying vec2 vUv;
void main() {
  vec2 p = vUv; p.x *= r.x / r.y; float s = t * .05;
  // clear-water light: domain-warped interference bands
  vec2 q = p * 2.1 + m * .04; float a = 0.;
  for (int j = 0; j < 3; j++) {
    q += vec2(snoise(vec3(q * .55, s * .8 + float(j))), snoise(vec3(q * .55 + 5., s * .8 - float(j)))) * .42;
    a += abs(sin(q.x + q.y + t * .15)) * .33;
  }
  float diag = smoothstep(-.2, 1.2, (1. - vUv.x) * .5 + vUv.y * .6 + snoise(vec3(p * .6, s * .5)) * .15);
  vec3 col = mix(c[1], c[0], diag);
  vec3 lc = mix(c[4], uTint, smoothstep(-.4, .6, snoise(vec3(p * .7, s * .6))));
  col = mix(col, lc, pow(1. - a, 3.4) * uLines);
  col = mix(col, c[3], pow(1. - a, 1.6) * .3);
  // marble: long, fine veins from a warped sine
  vec2 mq = p + vec2(snoise(vec3(p * .9, 9.)), snoise(vec3(p * .9 + 3., 9.))) * .55 + vec2(0., s * .15);
  float ms = sin((mq.x * 1.3 + mq.y * 2.1) * 3.2 + snoise(vec3(mq * 2.2, 4.)) * 2.4);
  float vein = smoothstep(.07, 0., abs(ms)) * (.5 + .5 * snoise(vec3(mq * 1.5, 7.)));
  col = mix(col, c[2] * .9, clamp(vein, 0., 1.) * uVeins);
  // soft light pooled where the question box sits
  float ar = r.x / r.y;
  col = mix(col, uGlowCol, smoothstep(.6, 0., distance(vec2(vUv.x * ar, vUv.y), vec2(ar * .55, .48))) * uGlow);
  float g = fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453);
  col += (g - .5) * .02;
  gl_FragColor = vec4(col, 1.);
}`;

let started = false;

export async function startBackground(canvas) {
  if (started || !canvas) return;
  started = true;
  let THREE;
  try {
    THREE = await import("/assets/vendor/three.module.min.js");
  } catch {
    return; // decorative: the CSS background colour stays
  }
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: false, powerPreference: "low-power", failIfMajorPerformanceCaveat: true });
  } catch {
    return; // no WebGL
  }
  const scene = new THREE.Scene();
  const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  const theme = () => THEMES[document.documentElement.dataset.theme === "dark" ? "dark" : "light"];
  const u = {
    t: { value: 0 }, r: { value: new THREE.Vector2(1, 1) }, m: { value: new THREE.Vector2() },
    c: { value: theme().cols.map((x) => new THREE.Color(x)) },
    uLines: { value: theme().lines }, uVeins: { value: theme().veins }, uGlow: { value: theme().glow },
    uTint: { value: new THREE.Color(theme().tint || theme().cols[4]) }, uGlowCol: { value: new THREE.Color(theme().glowCol || theme().cols[4]) },
  };
  const mat = new THREE.ShaderMaterial({
    uniforms: u,
    vertexShader: "varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }",
    fragmentShader: FRAGMENT,
  });
  const geo = new THREE.PlaneGeometry(2, 2);
  scene.add(new THREE.Mesh(geo, mat));

  const still = prefersReducedMotion();
  const resize = () => {
    const w = window.innerWidth, h = window.innerHeight;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2) * 0.5); // soft image, so half resolution is enough
    renderer.setSize(w, h, false);
    u.r.value.set(w, h);
    renderer.render(scene, camera); // resizing clears the canvas; redraw now (the still mode has no loop)
  };
  const applyTheme = () => {
    const th = theme();
    th.cols.forEach((x, i) => u.c.value[i].set(x));
    u.uLines.value = th.lines; u.uVeins.value = th.veins; u.uGlow.value = th.glow;
    u.uTint.value.set(th.tint || th.cols[4]); u.uGlowCol.value.set(th.glowCol || th.cols[4]);
    renderer.render(scene, camera);
  };

  const target = new THREE.Vector2();
  const onMove = (e) => target.set(e.clientX / window.innerWidth * 2 - 1, e.clientY / window.innerHeight * 2 - 1);
  let last = 0;
  let clock = 0;
  const frame = (now) => {
    if (now - last >= 33) { // ~30 fps is plenty for slow light
      const dt = Math.min(0.1, (now - (last || now)) / 1000);
      last = now;
      clock += dt;
      u.t.value = clock;
      u.m.value.lerp(target, 0.04);
      renderer.render(scene, camera);
    }
  };

  resize();
  window.addEventListener("resize", resize);
  canvas.addEventListener("webglcontextlost", (e) => e.preventDefault());
  canvas.addEventListener("webglcontextrestored", () => renderer.render(scene, camera));
  new MutationObserver(applyTheme).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  if (still) {
    u.t.value = 12;
    renderer.render(scene, camera);
  } else {
    window.addEventListener("pointermove", onMove, { passive: true });
    renderer.setAnimationLoop(frame); // requestAnimationFrame underneath: paused automatically in background tabs
  }
  requestAnimationFrame(() => canvas.classList.add("ready"));
  if (document.hidden) { renderer.render(scene, camera); canvas.classList.add("ready"); }
}
