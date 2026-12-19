// Dot globe for the Climate Stress Tester.
//
// Two layers: land dots shaded by the portfolio's loss intensity near holdings, and the holdings
// themselves (hollow when they carry no loss). The layer follows the open dashboard tab. On a change,
// the dots whose value changes break away from the sphere, dissolve through a 4x4 Bayer dither, and
// re-form carrying the new values; dots that keep their value stay put.

const DURATION = 760; // ms, whole transition
const REDUCED = window.matchMedia("(prefers-reduced-motion: reduce)");
const COARSE = window.matchMedia("(pointer: coarse)");

// ---------------------------------------------------------------- data helpers

function bytes(b64) {
  if (b64 instanceof Uint8Array) return b64;
  const bin = atob(b64 || "");
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

// Same Fibonacci lattice as globe.py: lat = asin(1 - 2(i + .5)/n), lon = golden-angle spiral.
function lattice(n) {
  const pos = new Float32Array(n * 3);
  const lat = new Float32Array(n);
  const lon = new Float32Array(n);
  const golden = Math.PI * (1 + Math.sqrt(5));
  for (let i = 0; i < n; i++) {
    const k = i + 0.5;
    const la = Math.asin(1 - (2 * k) / n);
    const loDeg = ((((golden * k * 180) / Math.PI + 180) % 360) + 360) % 360 - 180;
    const lo = (loDeg * Math.PI) / 180;
    lat[i] = la;
    lon[i] = lo;
    pos[i * 3] = Math.cos(la) * Math.sin(lo);
    pos[i * 3 + 1] = Math.sin(la);
    pos[i * 3 + 2] = Math.cos(la) * Math.cos(lo);
  }
  return { pos, lat, lon };
}

function unit(latDeg, lonDeg) {
  const la = (latDeg * Math.PI) / 180;
  const lo = (lonDeg * Math.PI) / 180;
  return [Math.cos(la) * Math.sin(lo), Math.sin(la), Math.cos(la) * Math.cos(lo)];
}

function seeds(n, salt) {
  const s = new Float32Array(n);
  let x = 2463534242 ^ salt;
  for (let i = 0; i < n; i++) {
    x ^= x << 13;
    x ^= x >>> 17;
    x ^= x << 5;
    s[i] = ((x >>> 0) % 100000) / 100000;
  }
  return s;
}

// ---------------------------------------------------------------- shaders

const COMMON = `
float bayer2(vec2 a) { a = floor(a); return fract(a.x / 2.0 + a.y * a.y * 0.75); }
float bayer4(vec2 a) { return bayer2(0.5 * a) * 0.25 + bayer2(a); }
vec3 ramp(float t) {
  vec3 a = vec3(0.961, 0.769, 0.318); // amber   #f5c451
  vec3 b = vec3(0.941, 0.541, 0.235); // orange  #f08a3c
  vec3 c = vec3(0.886, 0.278, 0.361); // red     #e2475c
  vec3 d = vec3(0.761, 0.231, 0.604); // magenta #c23b9a
  if (t < 0.4) return mix(a, b, t / 0.4);
  if (t < 0.7) return mix(b, c, (t - 0.4) / 0.3);
  return mix(c, d, (t - 0.7) / 0.3);
}
`;

// Shared motion: each changing point leaves the sphere and comes back, staggered by its seed.
const MOTION = `
uniform mat3 u_rot;
uniform vec2 u_scale;
uniform vec2 u_center;
uniform float u_t;
uniform float u_motion;
float localT(float seed) { return clamp(u_t * 1.45 - seed * 0.45, 0.0, 1.0); }
vec3 burst(vec3 p, float seed, float amount) {
  vec3 jitter = vec3(fract(seed * 91.7), fract(seed * 37.3), fract(seed * 13.1)) - 0.5;
  return p + (p * 0.28 + jitter * 0.55) * amount * u_motion;
}
`;

const DOT_VS = `
precision mediump float;
attribute vec3 a_pos;
attribute float a_land;
attribute float a_v0;
attribute float a_v1;
attribute float a_seed;
uniform float u_size;
varying float v_val;
varying float v_alpha;
varying float v_land;
varying float v_z;
${MOTION}
void main() {
  float changed = step(0.5, abs(a_v1 - a_v0));
  float lt = localT(a_seed);
  float b = sin(lt * 3.14159265) * changed;
  vec3 p = u_rot * burst(a_pos, a_seed, b);
  v_val = (lt < 0.5 ? a_v0 : a_v1) / 255.0;
  v_land = a_land;
  v_z = p.z;
  float limb = smoothstep(-0.02, 0.22, p.z);
  v_alpha = limb * (1.0 - b * 0.96);
  gl_Position = vec4(p.x * u_scale.x + u_center.x, p.y * u_scale.y + u_center.y, 0.0, 1.0);
  float s = a_land > 0.5 ? 1.0 : 0.62;
  gl_PointSize = p.z < -0.02 ? 0.0 : u_size * s * (0.72 + 0.28 * p.z);
}
`;

const DOT_FS = `
precision mediump float;
varying float v_val;
varying float v_alpha;
varying float v_land;
varying float v_z;
${COMMON}
void main() {
  vec2 c = gl_PointCoord - 0.5;
  if (dot(c, c) > 0.25) discard;
  if (bayer4(gl_FragCoord.xy) >= v_alpha) discard;
  vec3 ocean = vec3(0.090, 0.118, 0.165);
  vec3 land = vec3(0.200, 0.243, 0.314);
  vec3 col = v_land < 0.5 ? ocean : (v_val <= 0.0 ? land : ramp(v_val));
  float shade = 0.62 + 0.38 * clamp(v_z, 0.0, 1.0);
  gl_FragColor = vec4(col * shade, 1.0);
}
`;

const HOLD_VS = `
precision mediump float;
attribute vec3 a_pos;
attribute float a_l0;
attribute float a_l1;
attribute float a_e0;
attribute float a_e1;
attribute float a_seed;
uniform float u_size;
uniform float u_focus;
uniform float u_pulse;
uniform float u_index_focus;
attribute float a_index;
varying float v_level;
varying float v_emph;
varying float v_alpha;
varying float v_focus;
${MOTION}
void main() {
  float changed = max(step(0.5, abs(a_l1 - a_l0)), step(0.5, abs(a_e1 - a_e0)));
  float lt = localT(a_seed);
  float b = sin(lt * 3.14159265) * changed;
  vec3 p = u_rot * burst(a_pos, a_seed, b * 1.3);
  bool late = lt >= 0.5;
  v_level = (late ? a_l1 : a_l0) / 255.0;
  v_emph = late ? a_e1 : a_e0;
  v_focus = (u_focus > 0.5 && abs(a_index - u_index_focus) < 0.5) ? 1.0 : 0.0;
  v_alpha = smoothstep(-0.02, 0.2, p.z) * (1.0 - b * 0.96);
  gl_Position = vec4(p.x * u_scale.x + u_center.x, p.y * u_scale.y + u_center.y, 0.0, 1.0);
  float s = u_size * (v_emph > 0.5 ? 1.55 : 1.0) * (v_focus > 0.5 ? 1.9 + 0.25 * u_pulse : 1.0);
  gl_PointSize = p.z < -0.02 ? 0.0 : s;
}
`;

const HOLD_FS = `
precision mediump float;
varying float v_level;
varying float v_emph;
varying float v_alpha;
varying float v_focus;
${COMMON}
void main() {
  vec2 c = gl_PointCoord - 0.5;
  float r = length(c) * 2.0;
  if (r > 1.0) discard;
  if (bayer4(gl_FragCoord.xy) >= v_alpha) discard;
  vec3 ink = vec3(0.906, 0.918, 0.941);
  vec3 night = vec3(0.043, 0.059, 0.086);
  vec3 col;
  if (v_level <= 0.0) {
    // Holding with no loss: a ring, so it reads as present but empty.
    if (r < 0.52) discard;
    col = vec3(0.604, 0.643, 0.706);
  } else {
    col = r > 0.78 ? (v_emph > 0.5 || v_focus > 0.5 ? ink : night) : ramp(v_level);
  }
  if (v_focus > 0.5 && r > 0.86) col = ink;
  gl_FragColor = vec4(col, 1.0);
}
`;

function compile(gl, vs, fs) {
  const prog = gl.createProgram();
  for (const [type, src] of [
    [gl.VERTEX_SHADER, vs],
    [gl.FRAGMENT_SHADER, fs],
  ]) {
    const sh = gl.createShader(type);
    gl.shaderSource(sh, src);
    gl.compileShader(sh);
    if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(sh));
    gl.attachShader(prog, sh);
  }
  gl.linkProgram(prog);
  if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog));
  return prog;
}

// ---------------------------------------------------------------- the globe

class Globe {
  constructor(root) {
    this.root = root;
    this.yaw = 0;
    this.pitch = 0.35;
    this.vyaw = 0;
    this.vpitch = 0;
    this.target = null; // {yaw, pitch} to ease towards
    this.lastInput = 0;
    this.t = 1;
    this.tStart = 0;
    this.tab = null;
    this.layerKey = null;
    this.pulse = 0;
    this.visible = true;

    root.innerHTML = `
      <canvas tabindex="0" aria-label="Globe of holdings and loss intensity. Drag or use arrow keys to turn it."></canvas>
      <div class="globe-head"><div class="globe-title"></div><div class="globe-caption"></div></div>
      <div class="globe-legend"><span class="hi"></span><span class="bar"></span><span class="lo"></span></div>
      <div class="globe-key">
        <span class="k-field"><i class="field"></i>Loss intensity near holdings</span>
        <span><i class="loss"></i>Holding with loss</span>
        <span><i class="none"></i>Holding, no loss</span>
      </div>
      <div class="globe-callouts" aria-hidden="true"></div>
      <div class="globe-tip" role="status" aria-live="polite"></div>`;
    this.canvas = root.querySelector("canvas");
    this.tip = root.querySelector(".globe-tip");
    this.titleEl = root.querySelector(".globe-title");
    this.captionEl = root.querySelector(".globe-caption");
    this.legend = root.querySelector(".globe-legend");
    this.fieldKey = root.querySelector(".k-field");
    this.calloutBox = root.querySelector(".globe-callouts");
    this.callouts = [];

    this.gl = this.canvas.getContext("webgl", { antialias: false, alpha: true, premultipliedAlpha: true });
    if (!this.gl) {
      this.ctx = this.canvas.getContext("2d");
    } else {
      this.progDots = compile(this.gl, DOT_VS, DOT_FS);
      this.progHold = compile(this.gl, HOLD_VS, HOLD_FS);
      this.buffers = {};
    }
    this.bindInput();
    this.resizeObs = new ResizeObserver(() => this.resize());
    this.resizeObs.observe(root);
    this.ioObs = new IntersectionObserver((e) => {
      this.visible = e[0].isIntersecting;
      if (this.visible) this.loop();
    });
    this.ioObs.observe(root);
    this.resize();
  }

  destroy() {
    cancelAnimationFrame(this.raf);
    this.resizeObs.disconnect();
    this.ioObs.disconnect();
  }

  // -------------------------------------------------------------- data

  setData(data) {
    const sig = `${data.n}|${data.land.length}|${data.holdings.lat.length}`;
    if (sig !== this.sig) {
      this.sig = sig;
      this.n = data.n;
      const lat = lattice(this.n);
      this.dotPos = lat.pos;
      const bits = bytes(data.land);
      this.land = new Float32Array(this.n);
      this.landIdx = [];
      for (let i = 0; i < this.n; i++) {
        if ((bits[i >> 3] >> (i & 7)) & 1) {
          this.land[i] = 1;
          this.landIdx.push(i);
        }
      }
      // Phones draw every other ocean dot: the sea is texture, not data.
      const keep = [];
      for (let i = 0; i < this.n; i++) if (this.land[i] || !COARSE.matches || i % 2 === 0) keep.push(i);
      this.keep = Uint32Array.from(keep);
      this.dotSeed = seeds(this.n, 7);
      const h = data.holdings;
      this.hn = h.lat.length;
      this.names = h.name;
      this.holdPos = new Float32Array(this.hn * 3);
      for (let i = 0; i < this.hn; i++) this.holdPos.set(unit(h.lat[i], h.lon[i]), i * 3);
      this.holdSeed = seeds(this.hn, 11);
      this.shown = null; // force a fresh start
      if (h.center) {
        this.yaw = (-h.center[1] * Math.PI) / 180;
        this.pitch = Math.max(-1.1, Math.min(1.1, (h.center[0] * Math.PI) / 180));
      }
      this.uploadStatic();
    }
    this.layers = data.layers;
    this.defaultTab = data.default;
    this.show(this.tab || data.default, true);
  }

  decode(layer) {
    const field = new Float32Array(this.n);
    const f = bytes(layer.field);
    for (let j = 0; j < this.landIdx.length && j < f.length; j++) field[this.landIdx[j]] = f[j];
    return {
      field,
      levels: Float32Array.from(bytes(layer.levels)),
      emph: Float32Array.from(bytes(layer.emphasis)),
    };
  }

  /** Show the layer for a dashboard tab; a changed layer arrives through the dither transition. */
  show(tab, force = false) {
    if (!this.layers) {
      this.tab = tab;
      return;
    }
    if (!this.layers[tab]) tab = this.defaultTab;
    const layer = this.layers[tab];
    const key = `${tab}|${layer.sig}|${layer.focus}`;
    if (!force && key === this.layerKey) return;
    if (key === this.layerKey) {
      this.overlay(layer);
      return;
    }
    this.layerKey = key;
    this.tab = tab;
    this.switchTo(layer);
  }

  switchTo(layer) {
    const next = this.decode(layer);
    const prev = this.shown || next;
    this.from = prev;
    this.to = next;
    this.shown = next;
    this.focus = layer.focus;
    this.labels = layer.labels || [];
    if (layer.focus !== null && layer.focus !== undefined) {
      const p = this.holdPos.subarray(layer.focus * 3, layer.focus * 3 + 3);
      this.target = { yaw: Math.atan2(-p[0], p[2]), pitch: Math.asin(p[1]) };
    }
    this.overlay(layer);
    this.pickCallouts(next);
    if (this.gl) {
      this.uploadDynamic();
      const first = prev === next;
      this.t = first ? 1 : 0;
      this.tStart = performance.now();
    }
    this.loop();
  }

  // The holdings worth naming in this view: the selected one, else the emphasised ones (or all) by loss.
  pickCallouts(state) {
    const max = this.w && this.w < 440 ? 3 : 5;
    let idx;
    if (this.focus != null) idx = [this.focus];
    else {
      const all = Array.from({ length: this.hn }, (_, i) => i).filter((i) => state.levels[i] > 0);
      const emph = all.filter((i) => state.emph[i] > 0);
      idx = (emph.length ? emph : all).sort((a, b) => state.levels[b] - state.levels[a]).slice(0, max);
    }
    this.calloutBox.replaceChildren();
    this.callouts = idx.map((i) => {
      const el = document.createElement("div");
      el.className = "globe-callout";
      el.innerHTML = '<span class="leader"></span><span class="chip"></span>';
      el.querySelector(".chip").textContent = this.names[i];
      this.calloutBox.appendChild(el);
      return { i, el };
    });
  }

  placeCallouts(m) {
    if (!this.callouts.length) return;
    const settled = this.t >= 1;
    const placed = [];
    for (const c of this.callouts) {
      const [x, y, z] = this.project(this.holdPos.subarray(c.i * 3, c.i * 3 + 3), m);
      const visible = settled && z > 0.18;
      c.el.style.opacity = visible ? String(Math.min(1, (z - 0.18) / 0.25)) : "0";
      if (!visible) continue;
      // Label up and to the right of its point (left near the right edge). If its box would overlap a label
      // already placed, move it further up until it is clear.
      const flip = x > this.w - 170;
      const width = 18 + 7 * this.names[c.i].length;
      const x0 = flip ? x - width : x;
      const x1 = flip ? x : x + width;
      let ly = y - 34;
      for (let k = 0; k < 8; k++) {
        const hit = placed.find((p) => x0 < p.x1 && x1 > p.x0 && Math.abs(p.y - ly) < 24);
        if (!hit) break;
        ly = hit.y - 26;
      }
      placed.push({ x0, x1, y: ly });
      c.el.style.transform = `translate(${x}px, ${y}px)`;
      c.el.classList.toggle("flip", flip);
      c.el.style.setProperty("--dy", `${ly - y}px`);
    }
  }

  overlay(layer) {
    // Keep hyphen-joined terms (SSP5-8.5, 1-in-100) on one line.
    this.titleEl.textContent = layer.title.replace(/(\w)-(?=[\w.])/g, "$1\u2011");
    this.captionEl.textContent = layer.caption;
    const hasField = layer.scale && layer.scale[1];
    this.legend.style.display = hasField ? "" : "none";
    this.fieldKey.style.display = hasField ? "" : "none";
    if (hasField) {
      this.legend.querySelector(".hi").textContent = layer.scale[1];
      this.legend.querySelector(".lo").textContent = layer.scale[0];
    }
  }

  // -------------------------------------------------------------- GL buffers

  buf(name, array) {
    const gl = this.gl;
    if (!this.buffers[name]) this.buffers[name] = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, this.buffers[name]);
    gl.bufferData(gl.ARRAY_BUFFER, array, gl.STATIC_DRAW);
  }

  uploadStatic() {
    if (!this.gl) return;
    const k = this.keep;
    const pos = new Float32Array(k.length * 3);
    const land = new Float32Array(k.length);
    const seed = new Float32Array(k.length);
    k.forEach((i, j) => {
      pos.set(this.dotPos.subarray(i * 3, i * 3 + 3), j * 3);
      land[j] = this.land[i];
      seed[j] = this.dotSeed[i];
    });
    this.buf("dotPos", pos);
    this.buf("dotLand", land);
    this.buf("dotSeed", seed);
    this.buf("holdPos", this.holdPos);
    this.buf("holdSeed", this.holdSeed);
    this.buf("holdIndex", Float32Array.from({ length: this.hn }, (_, i) => i));
  }

  uploadDynamic() {
    const pick = (a) => Float32Array.from(this.keep, (i) => a[i]);
    this.buf("dotV0", pick(this.from.field));
    this.buf("dotV1", pick(this.to.field));
    this.buf("holdL0", this.from.levels);
    this.buf("holdL1", this.to.levels);
    this.buf("holdE0", this.from.emph);
    this.buf("holdE1", this.to.emph);
  }

  attr(prog, name, buffer, size) {
    const gl = this.gl;
    const loc = gl.getAttribLocation(prog, name);
    if (loc < 0) return;
    gl.bindBuffer(gl.ARRAY_BUFFER, this.buffers[buffer]);
    gl.enableVertexAttribArray(loc);
    gl.vertexAttribPointer(loc, size, gl.FLOAT, false, 0, 0);
  }

  // -------------------------------------------------------------- geometry

  resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, COARSE.matches ? 1.5 : 2);
    const w = this.root.clientWidth;
    const h = this.root.clientHeight;
    if (!w || !h) return;
    this.dpr = dpr;
    this.w = w;
    this.h = h;
    this.canvas.width = Math.round(w * dpr);
    this.canvas.height = Math.round(h * dpr);
    // Leave room for the title above and the key below.
    // Centre the globe in the band between the title (top) and the key (bottom); it may run under the title.
    const narrow = w < 440;
    const top = narrow ? 52 : 96;
    const bottom = narrow ? 44 : 52;
    const band = Math.max(h - top - bottom, 120);
    this.radius = Math.min(w * (narrow ? 0.44 : 0.46), band * 0.52);
    this.cx = w / 2;
    this.cy = top + band / 2;
    this.draw();
  }

  rotation() {
    const cy = Math.cos(this.yaw), sy = Math.sin(this.yaw);
    const cp = Math.cos(this.pitch), sp = Math.sin(this.pitch);
    // R = Rx(pitch) * Ry(yaw), column-major for WebGL
    return new Float32Array([cy, sp * sy, -cp * sy, 0, cp, sp, sy, -sp * cy, cp * cy]);
  }

  project(p, m) {
    const x = m[0] * p[0] + m[3] * p[1] + m[6] * p[2];
    const y = m[1] * p[0] + m[4] * p[1] + m[7] * p[2];
    const z = m[2] * p[0] + m[5] * p[1] + m[8] * p[2];
    return [this.cx + x * this.radius, this.cy - y * this.radius, z];
  }

  // -------------------------------------------------------------- input

  bindInput() {
    const c = this.canvas;
    let drag = null;
    c.addEventListener("pointerdown", (e) => {
      this.lastInput = performance.now();
      if (e.pointerType === "touch") {
        drag = { touch: true, x: e.clientX, y: e.clientY };
        return; // touch scrolls the page; a tap selects
      }
      drag = { x: e.clientX, y: e.clientY, moved: 0 };
      this.target = null;
      c.setPointerCapture(e.pointerId);
    });
    c.addEventListener("pointermove", (e) => {
      if (drag && !drag.touch) {
        const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
        drag.x = e.clientX;
        drag.y = e.clientY;
        drag.moved += Math.abs(dx) + Math.abs(dy);
        const k = 1 / this.radius;
        this.yaw += dx * k;
        this.pitch = Math.max(-1.25, Math.min(1.25, this.pitch + dy * k));
        this.vyaw = dx * k;
        this.vpitch = dy * k;
        this.lastInput = performance.now();
        this.loop();
      } else if (!drag && e.pointerType === "mouse") {
        this.hover(e);
      }
    });
    const end = (e) => {
      if (drag && (drag.touch || drag.moved < 4)) this.hover(e, true);
      drag = null;
    };
    c.addEventListener("pointerup", end);
    c.addEventListener("pointercancel", () => (drag = null));
    c.addEventListener("pointerleave", () => this.tip.classList.remove("on"));
    c.addEventListener("keydown", (e) => {
      const step = 0.12;
      const moves = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] };
      if (!moves[e.key]) return;
      e.preventDefault();
      this.target = null;
      this.yaw += moves[e.key][0];
      this.pitch = Math.max(-1.25, Math.min(1.25, this.pitch + moves[e.key][1]));
      this.lastInput = performance.now();
      this.loop();
    });
  }

  hover(e, tap = false) {
    if (!this.hn) return;
    const r = this.canvas.getBoundingClientRect();
    const mx = e.clientX - r.left, my = e.clientY - r.top;
    const m = this.rotation();
    let best = -1, bestD = (tap ? 22 : 14) ** 2;
    for (let i = 0; i < this.hn; i++) {
      const [x, y, z] = this.project(this.holdPos.subarray(i * 3, i * 3 + 3), m);
      if (z < 0.05) continue;
      const d = (x - mx) ** 2 + (y - my) ** 2;
      if (d < bestD) {
        bestD = d;
        best = i;
      }
    }
    if (best < 0) {
      this.tip.classList.remove("on");
      return;
    }
    const [x, y] = this.project(this.holdPos.subarray(best * 3, best * 3 + 3), m);
    this.tip.innerHTML = "";
    const b = document.createElement("b");
    b.textContent = this.names[best];
    this.tip.appendChild(b);
    this.tip.appendChild(document.createTextNode(this.labels[best] || ""));
    this.tip.style.left = `${Math.min(Math.max(x, 110), this.w - 110)}px`;
    this.tip.style.top = `${Math.max(y, 60)}px`;
    this.tip.classList.add("on");
  }

  // -------------------------------------------------------------- frame loop

  loop() {
    if (this.raf || !this.visible) return;
    this.raf = requestAnimationFrame((now) => {
      this.raf = 0;
      const busy = this.step(now);
      this.draw(now);
      if (busy) this.loop();
    });
  }

  step(now) {
    let busy = false;
    const reduced = REDUCED.matches;
    if (this.t < 1) {
      this.t = Math.min(1, (now - this.tStart) / (reduced ? 260 : DURATION));
      busy = true;
    }
    if (this.target) {
      // Ease the view towards the focused holding, the short way round.
      let dy = this.target.yaw - this.yaw;
      dy = Math.atan2(Math.sin(dy), Math.cos(dy));
      const dp = this.target.pitch - this.pitch;
      const k = reduced ? 1 : 0.09;
      this.yaw += dy * k;
      this.pitch += dp * k;
      if (Math.abs(dy) + Math.abs(dp) < 0.001) this.target = null;
      busy = true;
    } else if (Math.abs(this.vyaw) + Math.abs(this.vpitch) > 1e-4) {
      // Inertia after a drag.
      this.yaw += this.vyaw;
      this.pitch = Math.max(-1.25, Math.min(1.25, this.pitch + this.vpitch));
      this.vyaw *= 0.93;
      this.vpitch *= 0.93;
      busy = true;
    } else if (!reduced && now - this.lastInput > 2500 && this.focus == null) {
      this.yaw += 0.0011; // slow turn while nobody is touching it
      busy = true;
    }
    if (this.focus != null) {
      this.pulse = 0.5 + 0.5 * Math.sin(now / 320);
      busy = busy || !reduced;
    }
    return busy;
  }

  draw() {
    if (!this.w) return;
    if (!this.gl) return this.draw2d();
    if (!this.from) return;
    const gl = this.gl;
    gl.viewport(0, 0, this.canvas.width, this.canvas.height);
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT);
    const rot = this.rotation();
    const sx = (this.radius / this.w) * 2, sy = (this.radius / this.h) * 2;
    const cx = (this.cx / this.w) * 2 - 1, cy = 1 - (this.cy / this.h) * 2;
    const ease = this.t < 1 ? this.t : 1;
    const common = (prog, size) => {
      gl.useProgram(prog);
      gl.uniformMatrix3fv(gl.getUniformLocation(prog, "u_rot"), false, rot);
      gl.uniform2f(gl.getUniformLocation(prog, "u_scale"), sx, sy);
      gl.uniform2f(gl.getUniformLocation(prog, "u_center"), cx, cy);
      gl.uniform1f(gl.getUniformLocation(prog, "u_t"), ease);
      gl.uniform1f(gl.getUniformLocation(prog, "u_motion"), REDUCED.matches ? 0 : 1);
      gl.uniform1f(gl.getUniformLocation(prog, "u_size"), size);
    };
    // Dot size follows the lattice spacing so the land reads as a continuous stipple.
    const spacing = Math.sqrt((4 * Math.PI) / this.n) * this.radius * this.dpr;
    common(this.progDots, Math.max(1.5, spacing * 0.62));
    this.attr(this.progDots, "a_pos", "dotPos", 3);
    this.attr(this.progDots, "a_land", "dotLand", 1);
    this.attr(this.progDots, "a_v0", "dotV0", 1);
    this.attr(this.progDots, "a_v1", "dotV1", 1);
    this.attr(this.progDots, "a_seed", "dotSeed", 1);
    gl.drawArrays(gl.POINTS, 0, this.keep.length);

    common(this.progHold, Math.max(6, this.radius * this.dpr * 0.028));
    gl.uniform1f(gl.getUniformLocation(this.progHold, "u_focus"), this.focus != null ? 1 : 0);
    gl.uniform1f(gl.getUniformLocation(this.progHold, "u_index_focus"), this.focus != null ? this.focus : -1);
    gl.uniform1f(gl.getUniformLocation(this.progHold, "u_pulse"), this.pulse);
    this.attr(this.progHold, "a_pos", "holdPos", 3);
    this.attr(this.progHold, "a_l0", "holdL0", 1);
    this.attr(this.progHold, "a_l1", "holdL1", 1);
    this.attr(this.progHold, "a_e0", "holdE0", 1);
    this.attr(this.progHold, "a_e1", "holdE1", 1);
    this.attr(this.progHold, "a_seed", "holdSeed", 1);
    this.attr(this.progHold, "a_index", "holdIndex", 1);
    gl.drawArrays(gl.POINTS, 0, this.hn);
    this.placeCallouts(rot);
  }

  // Without WebGL: the same globe drawn once per change on a 2D canvas, no animation.
  draw2d() {
    const ctx = this.ctx;
    if (!ctx || !this.shown) return;
    const d = this.dpr;
    ctx.setTransform(d, 0, 0, d, 0, 0);
    ctx.clearRect(0, 0, this.w, this.h);
    const m = this.rotation();
    const ramp = ["#f5c451", "#f08a3c", "#e2475c", "#c23b9a"];
    const col = (v) => ramp[Math.min(3, Math.floor(v * 4))];
    for (const i of this.keep) {
      const [x, y, z] = this.project(this.dotPos.subarray(i * 3, i * 3 + 3), m);
      if (z < 0) continue;
      const v = this.shown.field[i] / 255;
      ctx.fillStyle = this.land[i] ? (v > 0 ? col(v) : "#333e50") : "#171e2a";
      ctx.fillRect(x - 1, y - 1, this.land[i] ? 2 : 1.4, this.land[i] ? 2 : 1.4);
    }
    for (let i = 0; i < this.hn; i++) {
      const [x, y, z] = this.project(this.holdPos.subarray(i * 3, i * 3 + 3), m);
      if (z < 0.02) continue;
      const v = this.shown.levels[i] / 255;
      ctx.beginPath();
      ctx.arc(x, y, 3.5, 0, Math.PI * 2);
      if (v > 0) {
        ctx.fillStyle = col(v);
        ctx.fill();
      } else {
        ctx.strokeStyle = "#9aa4b4";
        ctx.stroke();
      }
    }
  }
}

export { Globe };
