// App state: what is selected, the assumptions, and the loaded data. Selections that make a useful link
// (portfolio, tab, scenario, horizon, metric) are mirrored in the URL.
import {
  creditRows,
  lifetime,
  portfolioCredit,
  portfolioLifetime,
  resolveModel,
  TODAY_CLIMATE,
  type Assumptions,
} from "./credit";
import { context, type Base, type Meta, type Variant } from "./model";
import { Results } from "./results";
import { NONE } from "./transition";

export const TABS = ["Dashboard", "Credit", "Assets", "Asset Detail", "Heat", "Review & Data Quality", "Method"] as const;
export type Tab = (typeof TABS)[number];
export const TAB_SLUGS: Record<Tab, string> = {
  Dashboard: "dashboard",
  Credit: "credit",
  Assets: "assets",
  "Asset Detail": "asset",
  Heat: "heat",
  "Review & Data Quality": "review",
  Method: "method",
};

export const PORTFOLIOS = [
  { slug: "global_large_power_plants", name: "Global Large Power Plants" },
  { slug: "india_thermal_power_fleet", name: "India Thermal Power Fleet" },
];

const BASE = import.meta.env.BASE_URL;

async function getJson<T>(path: string): Promise<T> {
  const r = await fetch(`${BASE}data/${path}`);
  if (!r.ok) throw new Error(`Could not load ${path} (${r.status}).`);
  return (await r.json()) as T;
}

export interface Ui {
  portfolio: string;
  tab: Tab;
  scenario: string;
  horizon: string;
  metric: string;
  band: "combined" | "climate";
  protection: string;
  dynamic: boolean;
  assetId: string | null;
  // credit assumptions, in the units the controls show
  ltv: number;
  sizing: number;
  tenor: number;
  rate: number; // %
  tariff: number;
  insured: number; // %
  life: number;
  discount: number; // %
  loanBook: string;
  transition: string;
  carbonModel: string;
  passContract: number; // %
  passMarket: number; // %
  contracted: number; // %
  outputResponse: string;
  includeFlagged: boolean;
  nerd: boolean; // show the maths behind every figure
}

export const DEFAULT_UI: Ui = {
  portfolio: PORTFOLIOS[0].slug,
  tab: "Dashboard",
  scenario: "ssp585",
  horizon: "2080",
  metric: "eal",
  band: "combined",
  protection: "flopros_min",
  dynamic: true,
  assetId: null,
  ltv: 0.6,
  sizing: 1.5,
  tenor: 20,
  rate: 8.5,
  tariff: 60,
  insured: 0,
  life: 25,
  discount: 9,
  loanBook: "run_off",
  transition: "current_policies",
  carbonModel: "median",
  passContract: 80,
  passMarket: 30,
  contracted: 87,
  outputResponse: "oldest_first",
  includeFlagged: false,
  nerd: false,
};

/** Model assumptions from the controls (which show rates and shares in %). */
export function toAssumptions(meta: Meta, u: Ui): Assumptions {
  return {
    ...meta.creditDefaults,
    ltv: u.ltv,
    sizing_dscr: u.sizing,
    loan_tenor_years: u.tenor,
    interest_rate: u.rate / 100,
    tariff_per_mwh: u.tariff,
    insured_share: u.insured / 100,
    asset_life_years: u.life,
    discount_rate: u.discount / 100,
    carbon_pass_through: u.passContract / 100,
    merchant_pass_through: u.passMarket / 100,
    contracted_share: u.contracted / 100,
    output_response: u.outputResponse,
    loan_book: u.loanBook,
  };
}

export const variantOf = (u: Pick<Ui, "dynamic" | "protection">) => `${u.dynamic ? "dyn" : "static"}-${u.protection}`;

function fromUrl(): Partial<Ui> {
  const q = new URLSearchParams(location.search);
  const out: Partial<Ui> = {};
  const p = q.get("portfolio")?.toLowerCase();
  if (p) {
    const hit = PORTFOLIOS.find((x) => x.slug === p || x.slug.split("_").includes(p));
    if (hit) out.portfolio = hit.slug;
  }
  const t = q.get("tab")?.toLowerCase();
  const tab = TABS.find((x) => TAB_SLUGS[x] === t);
  if (tab) out.tab = tab;
  const s = q.get("scenario");
  if (s === "ssp245" || s === "ssp585") out.scenario = s;
  const h = q.get("horizon");
  if (h && ["2030", "2050", "2080"].includes(h)) out.horizon = h;
  const m = q.get("metric");
  if (m && ["eal", "loss_rp100", "loss_rp250"].includes(m)) out.metric = m;
  if (q.get("nerd") === "1") out.nerd = true;
  return out;
}

class AppState {
  meta = $state.raw<Meta | null>(null);
  base = $state.raw<Base | null>(null);
  variant = $state.raw<Variant | null>(null);
  error = $state<string | null>(null);
  loading = $state(true);
  ui = $state<Ui>({ ...DEFAULT_UI, ...fromUrl() });

  variantName = $derived(variantOf(this.ui));

  results = $derived(this.base && this.variant ? new Results(this.base, this.variant) : null);

  assumptions = $derived(this.meta ? toAssumptions(this.meta, this.ui) : null);

  ctx = $derived(
    this.meta && this.base && this.variant && this.assumptions
      ? context(this.meta, this.base, this.variant, this.assumptions)
      : null,
  );

  excluded = $derived(this.ui.includeFlagged || !this.results ? new Set<string>() : this.results.flagged);

  /** Credit at every horizon and over each loan's life, for the chosen transition and NGFS model. */
  credit = $derived.by(() => {
    if (!this.ctx || !this.assumptions) return null;
    const a = this.assumptions;
    const model = resolveModel(this.ctx, a, this.ui.transition, this.ui.carbonModel);
    const rows = creditRows(this.ctx, a, this.ui.transition, model);
    const life = lifetime(this.ctx, rows, a, this.ui.transition, model, true);
    return {
      model,
      rows,
      loans: life.loans,
      years: life.years,
      portfolio: portfolioCredit(rows, this.excluded),
      lifetime: portfolioLifetime(life.loans, this.excluded),
    };
  });

  /** Lifetime loss in three steps (bps): today's climate without a carbon price (ordinary credit risk), then the
   * scenario's climate change, then the carbon transition on top. Used by Key Findings and nerd mode. */
  split = $derived.by(() => {
    const c = this.credit;
    const a = this.assumptions;
    const ctx = this.ctx;
    if (!c || !a || !ctx) return null;
    const total = c.lifetime.get(this.ui.scenario)?.lifetimeElBps ?? NaN;
    const plain = c.lifetime.get(TODAY_CLIMATE)?.lifetimeElBps ?? NaN; // the today's-climate path has no transition
    let physicalOnly = total;
    if (this.ui.transition !== NONE) {
      const model = resolveModel(ctx, a, NONE, this.ui.carbonModel);
      const { loans } = lifetime(ctx, creditRows(ctx, a, NONE, model), a, NONE, model);
      physicalOnly = portfolioLifetime(loans, this.excluded).get(this.ui.scenario)?.lifetimeElBps ?? NaN;
    }
    return { total, plain, transition: total - physicalOnly, physical: physicalOnly - plain };
  });

  /** Load meta once, then the portfolio's base data and the selected defence variant. */
  async load() {
    try {
      this.loading = true;
      this.error = null;
      const slug = this.ui.portfolio;
      const name = this.variantName;
      // Requests are shared, so overlapping loads (first visit, quick switches) never fetch a file twice.
      const [meta, base, variant] = await Promise.all([once("meta.json"), once<Base>(`${slug}/base.json`), once<Variant>(`${slug}/${name}.json`)]);
      if (slug !== this.ui.portfolio || name !== this.variantName) return; // a newer selection is loading
      this.meta ??= meta as Meta;
      this.base = base;
      this.variant = variant;
      if (!this.ui.assetId || !this.results?.index.has(this.ui.assetId)) this.ui.assetId = null;
    } catch (e) {
      this.error = e instanceof Error ? e.message : String(e);
    } finally {
      this.loading = false;
    }
  }

  syncUrl() {
    const q = new URLSearchParams();
    const u = this.ui;
    if (new URLSearchParams(location.search).get("intro") === "off") q.set("intro", "off"); // keep a no-summary link
    if (u.portfolio !== DEFAULT_UI.portfolio) q.set("portfolio", u.portfolio.split("_")[0]);
    if (u.tab !== DEFAULT_UI.tab) q.set("tab", TAB_SLUGS[u.tab]);
    if (u.scenario !== DEFAULT_UI.scenario) q.set("scenario", u.scenario);
    if (u.horizon !== DEFAULT_UI.horizon) q.set("horizon", u.horizon);
    if (u.metric !== DEFAULT_UI.metric) q.set("metric", u.metric);
    if (u.nerd) q.set("nerd", "1");
    const s = q.toString();
    const url = `${location.pathname}${s ? `?${s}` : ""}${location.hash}`;
    if (url !== `${location.pathname}${location.search}${location.hash}`) history.replaceState(null, "", url);
  }
}

const requests = new Map<string, Promise<unknown>>();
export function once<T>(path: string): Promise<T> {
  if (!requests.has(path)) {
    const p = getJson<T>(path);
    p.catch(() => requests.delete(path)); // a failed request can be retried
    requests.set(path, p);
  }
  return requests.get(path) as Promise<T>;
}

export const app = new AppState();
