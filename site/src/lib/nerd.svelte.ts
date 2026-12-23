// Nerd mode: the maths behind every figure, organised top down (the pyramid principle). The answer, lifetime
// credit loss, sits at the top; each node rests on the nodes below it, down to the hazard maths. Content is in
// nerd.json (shared word for word with the Streamlit app); live numbers fill its {{placeholders}}.
import { lifetimeMigration, migration } from "./credit";
import { col, num } from "./frame";
import data from "./nerd.json";
import { money } from "./format";
import { pct, SCENARIO_NAMES, TOTAL } from "./results";
import { app } from "./state.svelte";

export interface MathsNode {
  id: string;
  parent: string | null;
  title: string;
  answer: string;
  tex: string;
  more: { label: string; tex: string }[];
  symbols: { tex: string; text: string }[];
  notes: string[];
  sources: string[];
  code: string;
}

export const NODES = (data as { nodes: MathsNode[] }).nodes;
export const BY_ID = new Map(NODES.map((n) => [n.id, n]));
export const ROOT = NODES.find((n) => n.parent === null)!;

export const children = (id: string) => NODES.filter((n) => n.parent === id);

/** The node's place in the pyramid: the answer first, the node last. */
export function path(id: string): MathsNode[] {
  const out: MathsNode[] = [];
  for (let n = BY_ID.get(id); n; n = n.parent ? BY_ID.get(n.parent) : undefined) out.unshift(n);
  return out;
}

export const depth = (id: string) => path(id).length - 1;

export function fill(text: string, values: Record<string, string>): string {
  return text.replace(/\{\{(\w+)\}\}/g, (_, k: string) => values[k] ?? "–");
}

const int = (v: number) => (Number.isFinite(v) ? Math.round(v).toLocaleString("en-US") : "–");
const signedInt = (v: number) => (Number.isFinite(v) ? `${v >= 0 ? "+" : "−"}${int(Math.abs(v))}` : "–");
const share = (v: number, d = 0) => (Number.isFinite(v) ? `${(v * 100).toFixed(d)}%` : "–");

/** Live numbers for the placeholders and the map's headline per node. Computed only while nerd mode is on. */
class Nerd {
  values = $derived.by((): Record<string, string> => {
    if (!app.ui.nerd) return {};
    const u = app.ui;
    const r = app.results;
    const meta = app.meta;
    const base = app.base;
    if (!r || !meta || !base) return {};
    const unit = base.currency;
    const v: Record<string, string> = {
      scen: SCENARIO_NAMES[u.scenario],
      horizon: u.horizon,
      trans: meta.transitions[u.transition],
      metric: "expected annual loss",
      defence_mode: `${meta.protectionModes[u.protection]}${u.dynamic ? ", defences holding their height" : ", defences raised in step"}`,
      flagged: String(r.flagged.size),
    };

    // Physical
    const eal = r.total(TOTAL, "eal", u.scenario, u.horizon);
    v.eal = money(eal.central, unit);
    v.eal_pct = `${pct(eal, r.totalValue).central.toFixed(2)}%`;
    const rp = u.metric === "loss_rp250" ? 250 : 100;
    v.rp = `1-in-${rp}`;
    v.event = money(r.total(TOTAL, `loss_rp${rp}`, u.scenario, u.horizon).central, unit);
    const sel = pct(r.total(TOTAL, u.metric, u.scenario, u.horizon), r.totalValue);
    v.central_pct = `${sel.central.toFixed(2)}%`;
    v.comb_lo = `${sel.combinedLow.toFixed(2)}%`;
    v.comb_hi = `${sel.combinedHigh.toFixed(2)}%`;
    const losses = r.assets(TOTAL, u.metric, u.scenario, u.horizon).map((b) => b.central).filter((x) => x > 0);
    const sum = losses.reduce((s, x) => s + x, 0);
    const hhi = sum > 0 ? losses.reduce((s, x) => s + (x / sum) ** 2, 0) : NaN;
    v.hhi = Number.isFinite(hhi) ? hhi.toFixed(3) : "–";
    v.n_eff = Number.isFinite(hhi) ? (1 / hhi).toFixed(1) : "–";
    v.n_exposed = String(losses.length);
    v.top10 = sum > 0 ? share([...losses].sort((a, b) => b - a).slice(0, 10).reduce((s, x) => s + x, 0) / sum) : "–";

    // Heat (portfolio totals, central)
    const h = base.heat?.totals;
    const heatAt = (metric: string) => {
      if (!h) return NaN;
      const sc = col<string>(h, "scenario"), hz = col<string>(h, "horizon"), mt = col<string>(h, "metric"), ce = num(h, "central");
      for (let i = 0; i < h.n; i++) if (sc[i] === u.scenario && hz[i] === u.horizon && mt[i] === metric) return ce[i];
      return NaN;
    };
    const cdd = heatAt("cdd_change_pct");
    const wl = heatAt("work_loss_change_pp");
    v.cdd = Number.isFinite(cdd) ? `${cdd >= 0 ? "+" : "−"}${Math.abs(cdd).toFixed(0)}%` : "n/a";
    v.wl = Number.isFinite(wl) ? `${wl >= 0 ? "+" : "−"}${Math.abs(wl).toFixed(1)} pp` : "n/a (reported to 2050)";

    // Credit
    const c = app.credit;
    const ctx = app.ctx;
    if (c && ctx) {
      const life = c.lifetime.get(u.scenario);
      const now = c.portfolio.find((p) => p.scenario === "baseline");
      const fut = c.portfolio.find((p) => p.scenario === u.scenario && p.horizon === u.horizon);
      v.life_bps = life ? int(life.lifetimeElBps) : "–";
      v.life_money = life ? money(life.lifetimeEl, unit) : "–";
      v.life_pd = life ? share(life.lifetimePd) : "–";
      v.model = c.model;
      v.ead_today = now ? money(now.ead, unit) : "–";
      const anyLive = !!fut && fut.loans > 0;
      v.dscr_line = anyLive
        ? `In ${u.horizon}, ${fut!.dscrBelow1} of the ${fut!.loans} loans still outstanding cannot cover their payments in an average year (DSCR below 1×).`
        : `Today's loans are all repaid before ${u.horizon}, so the year-by-year path below carries the risk.`;
      if (fut) {
        v.loans = String(fut.loans);
        v.dscr_below1 = String(fut.dscrBelow1);
        v.breaches = String(fut.eventBreaches);
        v.phys_cost = money(fut.physicalCost, unit);
        v.trans_cost = money(fut.transitionCost, unit);
        v.carbon_cost = money(fut.carbonCost, unit);
        v.util = share(fut.fossilUtilisation);
        v.retired = String(fut.retired);
        v.outstanding = share(fut.outstandingShare);
      }
      const live = c.rows.filter((x) => x.scenario === u.scenario && x.horizon === u.horizon && x.outstanding && !app.excluded.has(x.id));
      const ead = live.reduce((s, x) => s + x.ead, 0);
      v.lgd = ead > 0 ? share(live.reduce((s, x) => s + x.lgd * x.ead, 0) / ead) : "none outstanding";
      const m = anyLive
        ? migration(c.rows, ctx.scale, u.scenario, u.horizon, app.excluded)
        : lifetimeMigration(c.rows, c.loans, ctx.scale, u.scenario, app.excluded);
      v.migration_when = anyLive ? `in ${SCENARIO_NAMES[u.scenario]} ${u.horizon}` : "at their worst before repayment";
      v.downgraded = String(m.reduce((s, row, j) => s + row.reduce((t, n, k) => t + (k > j ? n : 0), 0), 0));
    }
    const sp = app.split;
    if (sp) {
      v.plain = int(sp.plain);
      v.d_phys = signedInt(sp.physical);
      v.d_trans = signedInt(sp.transition);
    }

    // One headline per node, for the map
    const hl: Record<string, string> = {
      lifetime: `${v.life_bps} bps`,
      pd: `${v.life_pd} lifetime`,
      migration: `${v.downgraded ?? "–"} downgraded`,
      dscr: `${v.breaches ?? "–"} event-year breaches`,
      loan: v.ead_today ?? "–",
      cost: c ? `${v.phys_cost} + ${v.trans_cost}` : "–",
      eal: `${v.eal} (${v.eal_pct})`,
      defences: meta.protectionModes[u.protection].replace(/ \(.*\)/, ""),
      uncertainty: `${v.comb_lo}–${v.comb_hi}`,
      concentration: `N_eff ${v.n_eff}`,
      flags: `${v.flagged} flagged`,
      event: v.event,
      downtime: "days a year",
      heat: `CDD ${v.cdd}`,
      transition: v.trans_cost ?? "–",
      ngfs_model: v.model ?? "–",
      sensitivity: "8 × 4 runs",
      lgd: v.lgd ?? "–",
      ead: `${v.outstanding ?? "–"} outstanding`,
      globe: "350 km kernel",
      damage: "JRC, Eberenz",
    };
    for (const [k, x] of Object.entries(hl)) v[`h_${k}`] = x;
    return v;
  });
}

export const nerd = new Nerd();

/** Which maths block is open on the page: one at a time, so opening a block closes the one before. */
export const openBlock = $state<{ key: string | null }>({ key: null });
