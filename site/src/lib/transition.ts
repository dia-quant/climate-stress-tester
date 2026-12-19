// Port of stresstest/transition.py: NGFS carbon prices, utilisation and oldest-first closure.
import { col, num, type Frame } from "./frame";
import { clip, interp, median } from "./num";

export const BASE_YEAR = 2025;
export const NONE = "none";
export const MEDIAN = "median";
export const WORLD = "World";

interface Series {
  years: number[];
  values: number[];
}

/** NGFS tables indexed for fast lookup. */
export class Ngfs {
  models: string[];
  private regions = new Set<string>();
  private prices = new Map<string, Series>(); // scenario|region|model
  private gen = new Map<string, Series>(); // scenario|region|model|fuel
  private fuels = new Set<string>();
  private age = new Map<string, { years: number[]; capacity: number[]; total: number }>(); // region|fuel
  private priceCache = new Map<string, number>();
  private utilCache = new Map<string, number>();
  private posCache = new Map<string, [number, number] | null>();

  constructor(prices: Frame, generation: Frame, ageProfile: Frame, models: string[]) {
    this.models = models;
    const group = (f: Frame, keys: string[], x: string, y: string, into: Map<string, Series>) => {
      const ks = keys.map((k) => col<string>(f, k));
      const xs = num(f, x);
      const ys = num(f, y);
      for (let i = 0; i < f.n; i++) {
        const key = ks.map((c) => c[i]).join("|");
        let s = into.get(key);
        if (!s) into.set(key, (s = { years: [], values: [] }));
        s.years.push(xs[i]);
        s.values.push(ys[i]);
      }
      for (const s of into.values()) {
        const order = s.years.map((_, i) => i).sort((a, b) => s.years[a] - s.years[b]);
        s.years = order.map((i) => s.years[i]);
        s.values = order.map((i) => s.values[i]);
      }
    };
    group(prices, ["scenario", "region", "model"], "year", "price", this.prices);
    group(generation, ["scenario", "region", "model", "fuel"], "year", "generation_ej", this.gen);
    for (const r of col<string>(prices, "region")) this.regions.add(r);
    for (const f of col<string>(generation, "fuel")) this.fuels.add(f);
    const ar = col<string>(ageProfile, "region");
    const af = col<string>(ageProfile, "fuel");
    const ay = num(ageProfile, "commissioning_year");
    const ac = num(ageProfile, "capacity_mw");
    for (let i = 0; i < ageProfile.n; i++) {
      const key = `${ar[i]}|${af[i]}`;
      let e = this.age.get(key);
      if (!e) this.age.set(key, (e = { years: [], capacity: [], total: 0 }));
      e.years.push(ay[i]);
      e.capacity.push(ac[i]);
      e.total += ac[i];
    }
  }

  /** NGFS region used for a country: the country where the table has it, else the world. */
  region(country: string | null): string {
    return country && this.regions.has(country) ? country : WORLD;
  }

  /** Carbon price (2024 USD/tCO2); "baseline" (today) and no scenario carry no price. */
  carbonPrice(scenario: string, horizon: string, region: string, model: string): number {
    if (scenario === NONE || horizon === "baseline") return 0;
    const key = `${scenario}|${horizon}|${region}|${model}`;
    const hit = this.priceCache.get(key);
    if (hit !== undefined) return hit;
    const reg = this.region(region);
    const year = parseInt(horizon, 10);
    const byModel: Record<string, number> = {};
    for (const m of this.models) {
      const s = this.prices.get(`${scenario}|${reg}|${m}`);
      if (s) byModel[m] = interp(year, s.years, s.values);
    }
    const vals = Object.values(byModel);
    if (!vals.length) throw new Error(`No NGFS carbon price for ${scenario} in ${region}`);
    const out = model === MEDIAN ? median(vals) : byModel[model];
    this.priceCache.set(key, out);
    return out;
  }

  /** Output of an existing plant relative to today, 0 to 1, for one NGFS model. */
  utilisation(scenario: string, horizon: string, region: string, fuel: string | null, model: string): number {
    if (scenario === NONE || horizon === "baseline" || !fuel || !this.fuels.has(fuel)) return 1;
    const key = `${scenario}|${horizon}|${region}|${fuel}|${model}`;
    const hit = this.utilCache.get(key);
    if (hit !== undefined) return hit;
    const s = this.gen.get(`${scenario}|${this.region(region)}|${model}|${fuel}`);
    if (!s) throw new Error(`No NGFS generation for ${fuel} in ${region}, ${scenario}, ${model}`);
    const base = interp(BASE_YEAR, s.years, s.values);
    const out = base <= 0 ? 1 : clip(interp(parseInt(horizon, 10), s.years, s.values) / base, 0, 1);
    this.utilCache.set(key, out);
    return out;
  }

  /** Share of the fleet's capacity commissioned before the plant's year, and up to and including it. */
  fleetPosition(region: string, fuel: string | null, year: number): [number, number] | null {
    if (!fuel || !Number.isFinite(year)) return null;
    const key = `${region}|${fuel}|${year}`;
    if (this.posCache.has(key)) return this.posCache.get(key)!;
    const e = this.age.get(`${this.region(region)}|${fuel}`);
    let out: [number, number] | null = null;
    if (e && e.total > 0) {
      const y = Math.trunc(year);
      let before = 0;
      let through = 0;
      for (let i = 0; i < e.years.length; i++) {
        if (e.years[i] < y) before += e.capacity[i];
        if (e.years[i] <= y) through += e.capacity[i];
      }
      out = [before / e.total, through / e.total];
    }
    this.posCache.set(key, out);
    return out;
  }
}

/** Output a plant keeps when its fleet falls to ``u`` and closes oldest first. */
export function oldestFirstShare(fleetUtilisation: number, position: [number, number] | null): number {
  const u = clip(fleetUtilisation, 0, 1);
  if (position === null || u === 0 || u === 1) return u;
  const [before, through] = position;
  const cut = 1 - u;
  if (through <= before) return before >= cut ? 1 : 0;
  return clip((through - cut) / (through - before), 0, 1);
}
