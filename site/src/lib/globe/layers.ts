// Globe layers per dashboard tab, computed in the browser from the same numbers the tab shows.
//
// Loss intensity on a land dot = Gaussian-weighted loss of the holdings near it (RADIUS_KM, cut off at three
// radii), log-scaled to 0-255. It shows where the portfolio's own losses cluster: land far from any holding
// stays neutral, because the model has no losses there.

export const RADIUS_KM = 350;
const EARTH_KM = 6371;

export interface Lattice {
  n: number;
  landIdx: Uint32Array; // lattice index of each land dot
  landXyz: Float64Array; // unit vectors of land dots
}

export function lattice(n: number, landB64: string): Lattice {
  const bin = atob(landB64);
  const idx: number[] = [];
  for (let i = 0; i < n; i++) if ((bin.charCodeAt(i >> 3) >> (i & 7)) & 1) idx.push(i);
  const golden = Math.PI * (1 + Math.sqrt(5));
  const xyz = new Float64Array(idx.length * 3);
  idx.forEach((i, j) => {
    const k = i + 0.5;
    const la = Math.asin(1 - (2 * k) / n);
    const lo = ((((((golden * k * 180) / Math.PI + 180) % 360) + 360) % 360) - 180) * (Math.PI / 180);
    xyz[j * 3] = Math.cos(la) * Math.cos(lo);
    xyz[j * 3 + 1] = Math.cos(la) * Math.sin(lo);
    xyz[j * 3 + 2] = Math.sin(la);
  });
  return { n, landIdx: Uint32Array.from(idx), landXyz: xyz };
}

function unit(lat: number, lon: number): [number, number, number] {
  const la = (lat * Math.PI) / 180;
  const lo = (lon * Math.PI) / 180;
  return [Math.cos(la) * Math.cos(lo), Math.cos(la) * Math.sin(lo), Math.sin(la)];
}

/** Loss intensity on the land dots (land order), 0 = no nearby loss. "sum" adds money; "mean" averages a rate. */
export function intensity(
  lat: Float64Array,
  lon: Float64Array,
  values: ArrayLike<number> | null,
  L: Lattice,
  mode: "sum" | "mean" = "sum",
): Uint8Array {
  const m = L.landIdx.length;
  const out = new Uint8Array(m);
  if (!values) return out;
  const pts: [number, number, number, number][] = [];
  for (let i = 0; i < lat.length; i++) {
    const v = values[i];
    if (Number.isFinite(v) && v > 0) pts.push([...unit(lat[i], lon[i]), v]);
  }
  if (!pts.length) return out;
  const cutCos = Math.cos((3 * RADIUS_KM) / EARTH_KM);
  const field = new Float64Array(m);
  const weight = new Float64Array(m);
  for (let j = 0; j < m; j++) {
    const x = L.landXyz[j * 3], y = L.landXyz[j * 3 + 1], z = L.landXyz[j * 3 + 2];
    let f = 0, w = 0;
    for (const [px, py, pz, v] of pts) {
      const c = x * px + y * py + z * pz;
      if (c < cutCos) continue;
      const d = (Math.acos(Math.min(1, c)) * EARTH_KM) / RADIUS_KM;
      const k = Math.exp(-d * d);
      f += k * v;
      w += k;
    }
    field[j] = mode === "mean" ? (w > 0.05 ? f / w : 0) : f;
    weight[j] = w;
  }
  const pos = Array.from(field).filter((v) => v > 0).sort((a, b) => a - b);
  if (!pos.length) return out;
  const top = pos[Math.min(pos.length - 1, Math.floor(0.99 * (pos.length - 1)))];
  const lo = top / 1e3;
  const span = Math.log(top / lo);
  for (let j = 0; j < m; j++) {
    if (field[j] <= 0) continue;
    const s = Math.min(1, Math.max(0, Math.log(Math.max(field[j], lo) / lo) / span));
    out[j] = Math.max(8, Math.round(s * 255));
  }
  return out;
}

/** 0 = no loss (drawn hollow); 1-255 = loss rank on a log scale. */
export function holdingLevels(values: ArrayLike<number>): Uint8Array {
  const out = new Uint8Array(values.length);
  const pos = Array.from(values).filter((v) => Number.isFinite(v) && v > 0).sort((a, b) => a - b);
  if (!pos.length) return out;
  const top = pos[Math.min(pos.length - 1, Math.floor(0.98 * (pos.length - 1)))];
  let lo = pos[0];
  if (top > 0) lo = Math.min(lo, top / 1e3);
  const span = Math.max(Math.log(top / lo), 1e-9);
  for (let i = 0; i < values.length; i++) {
    const v = values[i];
    if (!(Number.isFinite(v) && v > 0)) continue;
    out[i] = Math.round(Math.min(1, Math.max(0.04, Math.log(v / lo) / span)) * 254 + 1);
  }
  return out;
}

export interface GlobeLayer {
  title: string;
  caption: string;
  field: Uint8Array;
  levels: Uint8Array;
  emphasis: Uint8Array;
  labels: string[];
  scale: [string, string];
  focus: number | null;
  sig: string;
}

export function layer(opts: {
  title: string;
  caption: string;
  lat: Float64Array;
  lon: Float64Array;
  L: Lattice;
  field: ArrayLike<number> | null;
  holdings: ArrayLike<number>;
  labels: string[];
  scale: [string, string];
  mode?: "sum" | "mean";
  emphasis?: ArrayLike<boolean> | null;
  focus?: number | null;
}): GlobeLayer {
  const field = intensity(opts.lat, opts.lon, opts.field, opts.L, opts.mode ?? "sum");
  const levels = holdingLevels(opts.holdings);
  const emphasis = Uint8Array.from({ length: opts.lat.length }, (_, i) => (opts.emphasis?.[i] ? 1 : 0));
  return {
    title: opts.title,
    caption: opts.caption,
    field,
    levels,
    emphasis,
    labels: opts.labels,
    scale: opts.scale,
    focus: opts.focus ?? null,
    sig: `${hash(field)}-${hash(levels)}-${hash(emphasis)}`,
  };
}

function hash(a: Uint8Array): string {
  let h = 2166136261;
  for (let i = 0; i < a.length; i++) h = Math.imul(h ^ a[i], 16777619);
  return (h >>> 0).toString(36);
}
