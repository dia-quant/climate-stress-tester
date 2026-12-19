// Port of stresstest/credit.py. Every formula follows the Python line for line; tests/credit.test.ts checks
// the results against golden outputs written by scripts/export_site_data.py.
import { col, has, num, type Frame } from "./frame";
import { annuityFactor, clip, interp, remainingBalance } from "./num";
import { BASE_YEAR, MEDIAN, NONE, oldestFirstShare, type Ngfs } from "./transition";

export const HOURS_PER_YEAR = 8760;
export const TODAY_CLIMATE = "today_climate";
export const CONSTANT_BOOK_END = 2080;

export interface Grade {
  grade: string;
  minDscr: number | null;
  pd: number;
  moodys: string;
}

export interface Assumptions {
  ltv: number;
  sizing_dscr: number;
  loan_tenor_years: number;
  loan_start_year: number;
  loan_book: string;
  interest_rate: number;
  asset_life_years: number;
  discount_rate: number;
  insured_share: number;
  carbon_pass_through: number;
  merchant_pass_through: number;
  contracted_share: number;
  output_response: string;
  recovery_rate: number;
  lgd_floor: number;
  lgd_cap: number;
  tariff_per_mwh: number;
  capacity_factor: Record<string, number>;
  ebitda_margin: Record<string, number>;
  contribution_margin: Record<string, number>;
  ebitda_yield: number;
}

export class MasterScale {
  grades: string[];
  constructor(readonly scale: Grade[]) {
    this.grades = scale.map((g) => g.grade);
  }
  /** Grade and PD for a DSCR: the highest grade whose minimum the DSCR meets. */
  gradeFor(dscr: number): [string, number] {
    const d = Number.isNaN(dscr) ? Infinity : dscr;
    for (const g of this.scale) if (g.minDscr === null || d >= g.minDscr) return [g.grade, g.pd];
    const last = this.scale[this.scale.length - 1];
    return [last.grade, last.pd];
  }
  order(grade: string | null): number {
    return grade === null ? -1 : this.grades.indexOf(grade);
  }
}

// ------------------------------------------------------------------------------------------- inputs

export interface Loan {
  id: string;
  value: number;
  tenor: number;
  rate: number;
  ebitda: number;
  loan: number;
  debtService: number;
  start: number;
  maturity: number;
  contribution: number;
  lostPerDay: number;
  fuel: string | null;
  capacity: number;
  commissioning: number;
  insured: number;
  isPlant: boolean;
  emissions: number;
  contracted: number;
  passThrough: number;
  region: string;
}

const byFuel = (table: Record<string, number>, fuel: string) => table[fuel] ?? table.default;

/** Per-asset loan and earnings inputs; portfolio columns override the defaults (loan_book in Python). */
export function loanBook(pf: Frame, a: Assumptions, ngfs: Ngfs, emissionFactors: Record<string, number>): Loan[] {
  const ids = col<string>(pf, "asset_id");
  const value = num(pf, "value");
  const fuelCol = col<string | null>(pf, "fuel");
  const cap = num(pf, "capacity_mw");
  const year = num(pf, "commissioning_year");
  const country = col<string | null>(pf, "country");
  const opt = (name: string) => (has(pf, name) ? num(pf, name) : null);
  const over = {
    tariff: opt("tariff_per_mwh"),
    cf: opt("capacity_factor"),
    tenor: opt("loan_tenor_years"),
    rate: opt("interest_rate"),
    ebitda: opt("annual_ebitda"),
    loan: opt("loan_amount"),
    start: opt("loan_start_year"),
    insured: opt("insured_share"),
    emissions: opt("annual_emissions_t"),
    contracted: opt("contracted_share"),
  };
  const pick = (arr: Float64Array | null, i: number, fallback: number) =>
    arr && Number.isFinite(arr[i]) ? arr[i] : fallback;
  const af = (r: number, n: number) => annuityFactor(r, n);
  return ids.map((id, i) => {
    const fuel = fuelCol[i] ?? "default";
    const isPlant = Number.isFinite(cap[i]);
    const capacity = isPlant ? cap[i] : 0;
    const tariff = pick(over.tariff, i, a.tariff_per_mwh);
    const cf = pick(over.cf, i, byFuel(a.capacity_factor, fuel));
    const revenue = capacity * cf * HOURS_PER_YEAR * tariff;
    const ebitdaDefault = isPlant ? revenue * byFuel(a.ebitda_margin, fuel) : value[i] * a.ebitda_yield;
    const tenor = pick(over.tenor, i, a.loan_tenor_years);
    const rate = pick(over.rate, i, a.interest_rate);
    const ebitda = pick(over.ebitda, i, ebitdaDefault);
    const supportable = (Math.max(ebitda, 0) * af(rate, tenor)) / a.sizing_dscr;
    const loan = pick(over.loan, i, Math.min(value[i] * a.ltv, supportable));
    const start = pick(over.start, i, a.loan_start_year);
    const contribution = isPlant ? revenue * byFuel(a.contribution_margin, fuel) : 0;
    const estimate = capacity * cf * HOURS_PER_YEAR * (emissionFactors[fuel] ?? emissionFactors.default);
    const contracted = clip(pick(over.contracted, i, a.contracted_share), 0, 1);
    return {
      id,
      value: value[i],
      tenor,
      rate,
      ebitda,
      loan,
      debtService: loan / af(rate, tenor),
      start,
      maturity: start + tenor,
      contribution,
      lostPerDay: contribution / 365,
      fuel: isPlant ? fuel : null,
      capacity,
      commissioning: isPlant ? year[i] : NaN,
      insured: clip(pick(over.insured, i, a.insured_share), 0, 1),
      isPlant,
      emissions: pick(over.emissions, i, estimate),
      contracted,
      passThrough: contracted * a.carbon_pass_through + (1 - contracted) * a.merchant_pass_through,
      region: ngfs.region(country[i]),
    };
  });
}

/** Physical inputs per asset and scenario|horizon key, from the engine's results (central estimate). */
export interface Physical {
  keys: string[]; // "baseline|baseline", "ssp245|2030", ...
  eal: Map<string, Float64Array>;
  rp100: Map<string, Float64Array>;
  floodDays: Map<string, Float64Array>;
  floodDaysRp100: Map<string, Float64Array>;
  chronicDays: Map<string, Float64Array>;
}

export function physicalInputs(assets: Frame, chronic: Frame | null, ids: string[]): Physical {
  const index = new Map(ids.map((id, i) => [id, i]));
  const aid = col<string>(assets, "asset_id");
  const hz = col<string>(assets, "hazard");
  const sc = col<string>(assets, "scenario");
  const hor = col<string>(assets, "horizon");
  const met = col<string>(assets, "metric");
  const central = num(assets, "central");
  const tables: Record<string, Map<string, Float64Array>> = {
    eal: new Map(),
    loss_rp100: new Map(),
    downtime_days: new Map(),
    downtime_rp100: new Map(),
  };
  const keys: string[] = [];
  const get = (t: Map<string, Float64Array>, key: string) => {
    let a = t.get(key);
    if (!a) t.set(key, (a = new Float64Array(ids.length)));
    return a;
  };
  for (let i = 0; i < assets.n; i++) {
    if (hz[i] !== "total" || !(met[i] in tables)) continue;
    const key = `${sc[i]}|${hor[i]}`;
    if (!keys.includes(key)) keys.push(key);
    const j = index.get(aid[i]);
    if (j !== undefined) get(tables[met[i]], key)[j] = Number.isFinite(central[i]) ? central[i] : 0;
  }
  const chronicDays = new Map<string, Float64Array>();
  for (const key of keys) chronicDays.set(key, new Float64Array(ids.length));
  if (chronic) {
    const cid = col<string>(chronic, "asset_id");
    const cs = col<string>(chronic, "scenario");
    const ch = col<string>(chronic, "horizon");
    const cv = num(chronic, "central");
    for (let i = 0; i < chronic.n; i++) {
      const j = index.get(cid[i]);
      const t = chronicDays.get(`${cs[i]}|${ch[i]}`);
      if (j !== undefined && t && Number.isFinite(cv[i])) t[j] += cv[i];
    }
  }
  const order = (k: string) => (k === "baseline|baseline" ? "" : k);
  keys.sort((x, y) => order(x).localeCompare(order(y)));
  for (const t of Object.values(tables)) for (const k of keys) get(t, k);
  return {
    keys,
    eal: tables.eal,
    rp100: tables.loss_rp100,
    floodDays: tables.downtime_days,
    floodDaysRp100: tables.downtime_rp100,
    chronicDays,
  };
}

// ------------------------------------------------------------------------------------------- one horizon

export interface CreditRow {
  id: string;
  scenario: string;
  horizon: string;
  loan: Loan;
  outstanding: boolean;
  ead: number;
  biLoss: number;
  climateCost: number;
  eventCost: number;
  haircut: number;
  haircutPct: number;
  adjValue: number;
  ltvPre: number;
  ltv: number;
  dscrPre: number;
  dscr: number;
  dscrEvent: number;
  gradePre: string | null;
  pdPre: number;
  grade: string | null;
  pd: number;
  lgd: number;
  el: number;
  downtimeDays: number;
  downtimeRp100: number;
  floodDays: number;
  chronicDays: number;
  carbonPrice: number;
  utilisation: number;
  retired: boolean;
  carbonCost: number;
  outputLoss: number;
  transitionCost: number;
  totalCost: number;
  physicalHaircut: number;
  ngfsModel: string | null;
}

interface TransitionParts {
  price: number;
  util: number;
  carbon: number;
  cost: number;
  retired: boolean;
}

/** Carbon price, utilisation, carbon cost and transition cost for one loan in one horizon and model. */
function transitionOne(
  l: Loan,
  horizon: string,
  downtimeDays: number,
  a: Assumptions,
  transition: string,
  model: string,
  ngfs: Ngfs,
): TransitionParts {
  const price = ngfs.carbonPrice(transition, horizon, l.region, model);
  let util = 1;
  if (a.output_response !== "fixed") {
    const fleet = ngfs.utilisation(transition, horizon, l.region, l.fuel, model);
    if (a.output_response === "uniform") util = fleet;
    else if (a.output_response === "oldest_first") {
      const pos = l.fuel ? ngfs.fleetPosition(l.region, l.fuel, l.commissioning) : null;
      util = oldestFirstShare(fleet, pos);
    } else throw new Error(`Unknown output_response ${a.output_response}`);
  }
  let carbon = l.emissions * util * price * (1 - l.passThrough);
  if (a.output_response === "fixed") return { price, util, carbon, cost: carbon, retired: false };
  const fixed = Math.max(l.contribution - l.ebitda, 0);
  const running = l.contribution * util - carbon - fixed;
  const daysUp = 1 - clip(downtimeDays, 0, 365) / 365;
  const retired = l.isPlant && (l.contribution * util * daysUp - carbon - fixed < 0 || util <= 0);
  const plantCost = retired ? l.ebitda : l.ebitda - Math.max(running, 0);
  if (retired) {
    util = 0;
    carbon = 0;
  }
  return { price, util, carbon, cost: l.isPlant ? plantCost : carbon, retired };
}

export interface Context {
  book: Loan[];
  physical: Physical;
  ngfs: Ngfs;
  scale: MasterScale;
}

/** Credit metrics per loan, scenario and horizon for one NGFS model (credit_metrics with a concrete model). */
export function creditRows(ctx: Context, a: Assumptions, transition: string, model: string): CreditRow[] {
  const { book, physical, ngfs, scale } = ctx;
  const af = annuityFactor(a.discount_rate, a.asset_life_years);
  const out: CreditRow[] = [];
  for (const key of physical.keys) {
    const [scenario, horizon] = key.split("|");
    const eal = physical.eal.get(key)!;
    const rp100 = physical.rp100.get(key)!;
    const fd = physical.floodDays.get(key)!;
    const fd100 = physical.floodDaysRp100.get(key)!;
    const cd = physical.chronicDays.get(key)!;
    const year = horizon === "baseline" ? BASE_YEAR : parseInt(horizon, 10);
    book.forEach((l, i) => {
      const downtimeDays = Math.min(fd[i] + cd[i], 365);
      const downtimeRp100 = Math.min(fd100[i] + cd[i], 365);
      const t = transitionOne(l, horizon, downtimeDays, a, transition, model, ngfs);
      const lostPerDay = l.lostPerDay * t.util;
      const net = 1 - l.insured;
      const biLoss = downtimeDays * lostPerDay;
      const climateCost = eal[i] * net + biLoss;
      const eventCost = Math.max(rp100[i] * net + downtimeRp100 * lostPerDay, climateCost);
      const totalCost = climateCost + t.cost;
      const haircut = Math.min(totalCost * af, l.value);
      const adjValue = l.value - haircut;
      const ead =
        a.loan_book === "constant" ? l.loan : remainingBalance(l.loan, l.rate, l.tenor, year - l.start);
      const live = ead > 0;
      const service = live ? l.debtService : NaN;
      const dscrPre = l.ebitda / service;
      const dscr = (l.ebitda - totalCost) / service;
      const [gp, pp] = scale.gradeFor(dscrPre);
      const [g, p] = scale.gradeFor(dscr);
      const lgd = live ? clip(1 - (a.recovery_rate * adjValue) / ead, a.lgd_floor, a.lgd_cap) : 0;
      const pd = live ? p : 0;
      out.push({
        id: l.id,
        scenario,
        horizon,
        loan: l,
        outstanding: live,
        ead,
        biLoss,
        climateCost,
        eventCost,
        haircut,
        haircutPct: (haircut / l.value) * 100,
        adjValue,
        ltvPre: l.loan / l.value,
        ltv: !live ? 0 : adjValue > 0 ? ead / Math.max(adjValue, 1e-9) : Infinity,
        dscrPre,
        dscr,
        dscrEvent: (l.ebitda - eventCost - t.cost) / service,
        gradePre: live ? gp : null,
        pdPre: live ? pp : 0,
        grade: live ? g : null,
        pd,
        lgd,
        el: pd * lgd * ead,
        downtimeDays,
        downtimeRp100,
        floodDays: fd[i],
        chronicDays: cd[i],
        carbonPrice: t.price,
        utilisation: t.util,
        retired: t.retired,
        carbonCost: t.carbon,
        outputLoss: t.cost - t.carbon,
        transitionCost: t.cost,
        totalCost,
        physicalHaircut: Math.min(climateCost * af, l.value),
        ngfsModel: transition !== NONE && scenario !== "baseline" ? model : null,
      });
    });
  }
  return out;
}

// ------------------------------------------------------------------------------------------- lifetime

export interface LifetimeLoan {
  id: string;
  scenario: string;
  eadToday: number;
  maturity: number;
  lifetimeEl: number;
  lifetimePd: number;
  minDscr: number;
  worstGrade: string | null;
}

export interface LifetimeYear {
  id: string;
  scenario: string;
  year: number;
  ead: number;
  pd: number;
  el: number;
}

/** Transition cost per loan (rows) and year (columns), from the NGFS five-year grid. */
function transitionPath(
  ctx: Context,
  base: CreditRow[],
  a: Assumptions,
  transition: string,
  model: string,
  years: number[],
): Float64Array[] {
  const zeros = () => base.map(() => new Float64Array(years.length));
  if (transition === NONE || !years.length) return zeros();
  const last = Math.max(years[years.length - 1], BASE_YEAR);
  const grid: number[] = [];
  for (let y = BASE_YEAR; y < last + 5; y += 5) grid.push(y);
  return base.map((r) => {
    const values = grid.map((y, k) =>
      k === 0 ? 0 : transitionOne(r.loan, String(y), r.downtimeDays, a, transition, model, ctx.ngfs).cost,
    );
    return Float64Array.from(years, (y) => interp(y, grid, values));
  });
}

export function lifetime(
  ctx: Context,
  rows: CreditRow[],
  a: Assumptions,
  transition: string,
  model: string,
  withYears = false,
): { loans: LifetimeLoan[]; years: LifetimeYear[] } {
  const scale = ctx.scale;
  const afAsset = annuityFactor(a.discount_rate, a.asset_life_years);
  const base = rows.filter((r) => r.scenario === "baseline");
  const constant = a.loan_book === "constant";
  const last = constant
    ? CONSTANT_BOOK_END + 1
    : base.length
      ? Math.ceil(Math.max(...base.map((r) => r.loan.start + r.loan.tenor)))
      : BASE_YEAR;
  const years: number[] = [];
  for (let y = BASE_YEAR; y < Math.max(last, BASE_YEAR + 1); y++) years.push(y);
  const nY = years.length;

  const active = base.map((r) => years.map((y) => constant || (y - r.loan.start >= 0 && y - r.loan.start < r.loan.tenor)));
  const balance = base.map((r, i) =>
    Float64Array.from(years, (y, k) =>
      constant ? r.loan.loan : active[i][k] ? remainingBalance(r.loan.loan, r.loan.rate, r.loan.tenor, y - r.loan.start) : 0,
    ),
  );
  const discount = base.map((r) => Float64Array.from(years, (y) => (1 + r.loan.rate) ** -(y - BASE_YEAR + 1)));

  const todayPhysical = base.map((r) => r.climateCost);
  const paths = new Map<string, Float64Array[]>();
  paths.set(
    TODAY_CLIMATE,
    todayPhysical.map((c) => new Float64Array(nY).fill(c)),
  );
  const carbonPath = transitionPath(ctx, base, a, transition, model, years);
  const scenarios = [...new Set(rows.map((r) => r.scenario))].filter((s) => s !== "baseline");
  const byKey = new Map<string, CreditRow>();
  for (const r of rows) byKey.set(`${r.id}|${r.scenario}|${r.horizon}`, r);
  for (const sc of scenarios) {
    const anchors = [...new Set(rows.filter((r) => r.scenario === sc).map((r) => parseInt(r.horizon, 10)))].sort(
      (x, y) => x - y,
    );
    const xs = [BASE_YEAR, ...anchors];
    paths.set(
      sc,
      base.map((r, i) => {
        const ys = [todayPhysical[i], ...anchors.map((h) => byKey.get(`${r.id}|${sc}|${h}`)!.climateCost)];
        return Float64Array.from(years, (y, k) => interp(y, xs, ys) + carbonPath[i][k]);
      }),
    );
  }

  const loans: LifetimeLoan[] = [];
  const yearRows: LifetimeYear[] = [];
  for (const [scenario, cost] of paths) {
    base.forEach((r, i) => {
      const l = r.loan;
      let survival = 1;
      let el = 0;
      let noDefault = 1;
      let minDscr = Infinity;
      let worst: string | null = null;
      for (let k = 0; k < nY; k++) {
        const on = active[i][k];
        let pd = 0;
        let lgd = 0;
        if (on) {
          const dscr = (l.ebitda - cost[i][k]) / l.debtService;
          const [g, p] = scale.gradeFor(dscr);
          pd = p;
          if (dscr < minDscr) minDscr = dscr;
          if (worst === null || scale.order(g) > scale.order(worst)) worst = g;
          const adj = l.value - Math.min(cost[i][k] * afAsset, l.value);
          const raw = 1 - (a.recovery_rate * adj) / balance[i][k];
          lgd = Number.isNaN(raw) ? NaN : clip(raw, a.lgd_floor, a.lgd_cap);
        }
        const elYear = survival * pd * lgd * balance[i][k];
        if (on) el += elYear * discount[i][k];
        if (withYears) yearRows.push({ id: l.id, scenario, year: years[k], ead: balance[i][k], pd, el: on ? elYear : 0 });
        noDefault *= 1 - pd;
        survival *= 1 - pd;
      }
      loans.push({
        id: l.id,
        scenario,
        eadToday: nY ? balance[i][0] : 0,
        maturity: l.start + l.tenor,
        lifetimeEl: el,
        lifetimePd: 1 - noDefault,
        minDscr,
        worstGrade: worst,
      });
    });
  }
  return { loans, years: yearRows };
}

// ------------------------------------------------------------------------------------------- model choice

/** The NGFS model whose run gives the median lifetime expected loss (central_model). */
export function centralModel(ctx: Context, a: Assumptions, transition: string): string {
  const models = ctx.ngfs.models;
  if (transition === NONE) return models[0];
  const losses = models.map((m) => {
    const { loans } = lifetime(ctx, creditRows(ctx, a, transition, m), a, transition, m);
    return loans.reduce((s, l) => s + l.lifetimeEl, 0);
  });
  const ordered = models.map((m, i) => ({ m, i, loss: losses[i] })).sort((x, y) => x.loss - y.loss || x.i - y.i);
  return ordered[ordered.length >> 1].m;
}

export function resolveModel(ctx: Context, a: Assumptions, transition: string, carbonModel: string): string {
  return carbonModel === MEDIAN ? centralModel(ctx, a, transition) : carbonModel;
}

// ------------------------------------------------------------------------------------------- portfolio views

const weighted = (values: number[], weights: number[]) => {
  const total = weights.reduce((s, w) => s + w, 0);
  return total > 0 ? values.reduce((s, v, i) => s + v * weights[i], 0) / total : 1;
};

export interface PortfolioCredit {
  scenario: string;
  horizon: string;
  ead: number;
  outstandingShare: number;
  el: number;
  elBps: number;
  haircutPct: number;
  biLoss: number;
  physicalCost: number;
  transitionCost: number;
  carbonCost: number;
  outputLoss: number;
  retired: number;
  passThrough: number;
  fossilUtilisation: number;
  eventBreaches: number;
  dscrBelow1: number;
  ltvAbove80: number;
  loans: number;
  loansTotal: number;
}

export function portfolioCredit(rows: CreditRow[], exclude: Set<string>): PortfolioCredit[] {
  const groups = new Map<string, CreditRow[]>();
  for (const r of rows) {
    if (exclude.has(r.id)) continue;
    const k = `${r.scenario}|${r.horizon}`;
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k)!.push(r);
  }
  const sum = (xs: CreditRow[], f: (r: CreditRow) => number) => xs.reduce((s, r) => s + f(r), 0);
  return [...groups.entries()].map(([k, g]) => {
    const [scenario, horizon] = k.split("|");
    const live = g.filter((r) => r.outstanding);
    const ead = sum(live, (r) => r.ead);
    const loanSum = sum(g, (r) => r.loan.loan);
    const el = sum(live, (r) => r.el);
    return {
      scenario,
      horizon,
      ead,
      outstandingShare: loanSum ? ead / loanSum : 0,
      el,
      elBps: ead ? (el / ead) * 1e4 : NaN,
      haircutPct: (sum(g, (r) => r.haircut) / sum(g, (r) => r.loan.value)) * 100,
      biLoss: sum(g, (r) => r.biLoss),
      physicalCost: sum(g, (r) => r.climateCost),
      transitionCost: sum(g, (r) => r.transitionCost),
      carbonCost: sum(g, (r) => r.carbonCost),
      outputLoss: sum(g, (r) => r.outputLoss),
      retired: g.filter((r) => r.retired).length,
      passThrough: weighted(
        g.map((r) => r.loan.passThrough),
        g.map((r) => r.loan.emissions),
      ),
      fossilUtilisation: weighted(
        g.map((r) => r.utilisation),
        g.map((r) => (r.loan.fuel !== null ? r.loan.contribution : 0)),
      ),
      eventBreaches: live.filter((r) => r.dscrEvent < 1).length,
      dscrBelow1: live.filter((r) => r.dscr < 1).length,
      ltvAbove80: live.filter((r) => r.ltv > 0.8).length,
      loans: live.length,
      loansTotal: g.length,
    };
  });
}

export interface PortfolioLifetime {
  scenario: string;
  eadToday: number;
  lifetimeEl: number;
  lifetimePd: number;
  loans: number;
  lifetimeElBps: number;
}

export function portfolioLifetime(loans: LifetimeLoan[], exclude: Set<string>): Map<string, PortfolioLifetime> {
  const out = new Map<string, PortfolioLifetime>();
  const groups = new Map<string, LifetimeLoan[]>();
  for (const l of loans) {
    if (exclude.has(l.id)) continue;
    if (!groups.has(l.scenario)) groups.set(l.scenario, []);
    groups.get(l.scenario)!.push(l);
  }
  for (const [scenario, g] of groups) {
    const ead = g.reduce((s, l) => s + l.eadToday, 0);
    const el = g.reduce((s, l) => s + l.lifetimeEl, 0);
    out.set(scenario, {
      scenario,
      eadToday: ead,
      lifetimeEl: el,
      lifetimePd: weighted(
        g.map((l) => l.lifetimePd),
        g.map((l) => l.eadToday),
      ),
      loans: g.length,
      lifetimeElBps: ead > 0 ? (el / ead) * 1e4 : NaN,
    });
  }
  return out;
}

/** Loans by grade today (rows) and in the scenario (columns). */
export function migration(rows: CreditRow[], scale: MasterScale, scenario: string, horizon: string, exclude: Set<string>) {
  const today = new Map(rows.filter((r) => r.scenario === "baseline").map((r) => [r.id, r.grade]));
  const table = scale.grades.map(() => scale.grades.map(() => 0));
  for (const r of rows) {
    if (r.scenario !== scenario || r.horizon !== horizon || exclude.has(r.id)) continue;
    const t = today.get(r.id);
    if (t == null || r.grade == null) continue;
    table[scale.order(t)][scale.order(r.grade)]++;
  }
  return table;
}

/** Loans by grade today (rows) and worst grade before repayment (columns). */
export function lifetimeMigration(
  rows: CreditRow[],
  loans: LifetimeLoan[],
  scale: MasterScale,
  scenario: string,
  exclude: Set<string>,
) {
  const today = new Map(rows.filter((r) => r.scenario === "baseline").map((r) => [r.id, r.grade]));
  const table = scale.grades.map(() => scale.grades.map(() => 0));
  for (const l of loans) {
    if (l.scenario !== scenario || !(l.eadToday > 0) || exclude.has(l.id)) continue;
    const t = today.get(l.id);
    if (t == null || l.worstGrade == null) continue;
    table[scale.order(t)][scale.order(l.worstGrade)]++;
  }
  return table;
}
