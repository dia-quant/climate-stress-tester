// Indexed access to one portfolio's exported results (physical side, from the Python engine).
import { col, num, rows, type Frame } from "./frame";
import type { Base, Variant } from "./model";

export const TOTAL = "total";
export const RIVERINE = "riverine_flood";
export const COASTAL = "coastal_flood";
export const WIND = "cyclone_wind";
export const DAMAGE_HAZARDS = [COASTAL, RIVERINE, WIND] as const;
export const HAZARD_NAMES: Record<string, string> = {
  [RIVERINE]: "Riverine Flood",
  [COASTAL]: "Coastal Flood",
  [WIND]: "Cyclone Wind",
  [TOTAL]: "All Hazards",
};
export const METRIC_TITLES: Record<string, string> = {
  eal: "Expected Annual Loss",
  loss_rp100: "1-in-100 Year Event Loss",
  loss_rp250: "1-in-250 Year Event Loss",
};
export const SCENARIO_NAMES: Record<string, string> = { ssp245: "SSP2-4.5", ssp585: "SSP5-8.5", baseline: "Today" };

export interface Band {
  low: number;
  central: number;
  high: number;
  combinedLow: number;
  combinedHigh: number;
}

/** Bands as % of a value. */
export function pct(b: Band, value: number): Band {
  const f = value > 0 ? 100 / value : 0;
  return {
    low: b.low * f,
    central: b.central * f,
    high: b.high * f,
    combinedLow: b.combinedLow * f,
    combinedHigh: b.combinedHigh * f,
  };
}

export class Results {
  readonly ids: string[];
  readonly names: string[];
  readonly value: Float64Array;
  readonly lat: Float64Array;
  readonly lon: Float64Array;
  readonly index: Map<string, number>;
  readonly totalValue: number;
  readonly flagged: Set<string>;
  readonly portfolioRows: Record<string, unknown>[];
  private assetBands = new Map<string, Band[]>(); // hazard|metric|scenario|horizon -> per asset
  private totalBands = new Map<string, Band & { underReview: number }>();

  constructor(
    readonly base: Base,
    readonly variant: Variant,
  ) {
    const pf = base.portfolio;
    this.ids = col<string>(pf, "asset_id");
    this.names = col<string>(pf, "name").map((n, i) => n ?? this.ids[i]);
    this.value = num(pf, "value");
    this.lat = num(pf, "lat");
    this.lon = num(pf, "lon");
    this.index = new Map(this.ids.map((id, i) => [id, i]));
    this.totalValue = this.value.reduce((s, v) => s + v, 0);
    this.portfolioRows = rows(pf);
    this.flagged = new Set(col<string>(variant.review, "asset_id"));

    const a = variant.assets;
    const aid = col<string>(a, "asset_id");
    const hz = col<string>(a, "hazard");
    const sc = col<string>(a, "scenario");
    const hr = col<string>(a, "horizon");
    const mt = col<string>(a, "metric");
    const [lo, ce, hi, cl, ch] = ["low", "central", "high", "combined_low", "combined_high"].map((c) => num(a, c));
    for (let i = 0; i < a.n; i++) {
      const key = `${hz[i]}|${mt[i]}|${sc[i]}|${hr[i]}`;
      let arr = this.assetBands.get(key);
      if (!arr) {
        arr = this.ids.map(() => ({ low: 0, central: 0, high: 0, combinedLow: 0, combinedHigh: 0 }));
        this.assetBands.set(key, arr);
      }
      const j = this.index.get(aid[i]);
      if (j === undefined) continue;
      arr[j] = { low: lo[i] || 0, central: ce[i] || 0, high: hi[i] || 0, combinedLow: cl[i] || 0, combinedHigh: ch[i] || 0 };
    }
    const t = variant.totals;
    const th = col<string>(t, "hazard");
    const ts = col<string>(t, "scenario");
    const tr = col<string>(t, "horizon");
    const tm = col<string>(t, "metric");
    const [tlo, tce, thi, tcl, tch, tur] = ["low", "central", "high", "combined_low", "combined_high", "central_under_review"].map(
      (c) => num(t, c),
    );
    for (let i = 0; i < t.n; i++) {
      this.totalBands.set(`${th[i]}|${tm[i]}|${ts[i]}|${tr[i]}`, {
        low: tlo[i],
        central: tce[i],
        high: thi[i],
        combinedLow: tcl[i],
        combinedHigh: tch[i],
        underReview: tur[i] || 0,
      });
    }
  }

  /** Per-asset bands (money) for a hazard, metric, scenario and horizon. */
  assets(hazard: string, metric: string, scenario: string, horizon: string): Band[] {
    return this.assetBands.get(`${hazard}|${metric}|${scenario}|${horizon}`) ?? this.ids.map(() => zero());
  }

  total(hazard: string, metric: string, scenario: string, horizon: string) {
    return this.totalBands.get(`${hazard}|${metric}|${scenario}|${horizon}`) ?? { ...zero(), underReview: 0 };
  }

  /** Totals for one hazard and metric at every scenario and horizon (baseline first). */
  trajectory(hazard: string, metric: string) {
    const out: { scenario: string; horizon: string; band: Band }[] = [];
    for (const key of this.totalBands.keys()) {
      const [h, m, s, r] = key.split("|");
      if (h === hazard && m === metric) out.push({ scenario: s, horizon: r, band: pct(this.totalBands.get(key)!, this.totalValue) });
    }
    return out;
  }

  sources(scenario: string, horizon: string, metric: string) {
    const f = this.variant.sources;
    return rows<{ scenario: string; horizon: string; metric: string; source: string; low: number; central: number; high: number }>(f).filter(
      (r) => r.scenario === scenario && r.horizon === horizon && r.metric === metric,
    );
  }

  column<T = unknown>(name: string): T[] {
    return col<T>(this.base.portfolio, name);
  }
}

const zero = (): Band => ({ low: 0, central: 0, high: 0, combinedLow: 0, combinedHigh: 0 });

export function frameRows<T>(f: Frame | null | undefined): T[] {
  return f ? rows<T>(f) : [];
}
