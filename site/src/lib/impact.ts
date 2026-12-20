// How far one assumption moves the portfolio's lifetime expected loss, with every other setting as it is now.
// Run on demand (when an assumption's explanation opens), one model run per tick so the page stays responsive,
// and cached per setting.

import { creditRows, lifetime, portfolioLifetime, resolveModel } from "./credit";
import { context, type Variant } from "./model";
import { app, once, toAssumptions, variantOf, type Ui } from "./state.svelte";

export interface Impact {
  lo: number;
  hi: number;
  now: number;
  loAt: string;
  hiAt: string;
  scenario: string;
}

type Value = Ui[keyof Ui];

/** The values of one setting to try, and how to name each in the explanation. */
export interface Sweep {
  key: keyof Ui;
  values: Value[];
  label: (v: Value) => string;
}
const cache = new Map<string, Promise<Impact | null>>();
const tick = () => new Promise((r) => setTimeout(r, 0));

/** Points to try for a slider: its ends, three points between and the current value. */
export function sliderPoints(min: number, max: number, step: number, now: number): number[] {
  const snap = (v: number) => Math.round((v - min) / step) * step + min;
  return [...new Set([0, 0.25, 0.5, 0.75, 1].map((f) => +snap(min + f * (max - min)).toFixed(6)).concat(now))];
}

export function impactOf(key: keyof Ui, values: Value[], label: (v: Value) => string): Promise<Impact | null> {
  const { meta, base } = app;
  if (!meta || !base) return Promise.resolve(null);
  const ui = JSON.parse(JSON.stringify(app.ui)) as Ui;
  const settings = { ...ui, tab: null, assetId: null, metric: null, band: null, horizon: null };
  const id = JSON.stringify([key, values, settings]);
  const hit = cache.get(id);
  if (hit) return hit;
  const excluded = app.excluded;
  const job = (async (): Promise<Impact | null> => {
    const out: { v: Value; bps: number }[] = [];
    for (const v of values) {
      await tick();
      const u = { ...ui, [key]: v } as Ui;
      const variant = await once<Variant>(`${u.portfolio}/${variantOf(u)}.json`);
      const a = toAssumptions(meta, u);
      const ctx = context(meta, base, variant, a);
      const model = resolveModel(ctx, a, u.transition, u.carbonModel);
      const rows = creditRows(ctx, a, u.transition, model);
      const { loans } = lifetime(ctx, rows, a, u.transition, model);
      const bps = portfolioLifetime(loans, excluded).get(u.scenario)?.lifetimeElBps;
      if (bps !== undefined && Number.isFinite(bps)) out.push({ v, bps });
    }
    if (!out.length) return null;
    const lo = out.reduce((m, x) => (x.bps < m.bps ? x : m));
    const hi = out.reduce((m, x) => (x.bps > m.bps ? x : m));
    const now = out.find((x) => x.v === ui[key]) ?? lo;
    return { lo: lo.bps, hi: hi.bps, now: now.bps, loAt: label(lo.v), hiAt: label(hi.v), scenario: ui.scenario };
  })();
  job.catch(() => cache.delete(id));
  if (cache.size > 200) cache.clear();
  cache.set(id, job);
  return job;
}
