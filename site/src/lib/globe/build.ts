// One globe state per dashboard tab, from the same numbers the tab shows.
import { col, num } from "../frame";
import { money } from "../format";
import type { Base, Variant } from "../model";
import { METRIC_TITLES, SCENARIO_NAMES, TOTAL, type Results } from "../results";
import { TODAY_CLIMATE, type LifetimeLoan } from "../credit";
import { layer, type GlobeLayer, type Lattice } from "./layers";

const LOSS_SCALE: [string, string] = ["No nearby loss", "Higher loss"];

export function holdingsPayload(r: Results) {
  // Value-weighted centre of the holdings: where the globe first faces.
  let x = 0, y = 0, z = 0;
  r.ids.forEach((_, i) => {
    const la = (r.lat[i] * Math.PI) / 180, lo = (r.lon[i] * Math.PI) / 180, w = r.value[i] || 0;
    x += w * Math.cos(la) * Math.cos(lo);
    y += w * Math.cos(la) * Math.sin(lo);
    z += w * Math.sin(la);
  });
  const n = Math.hypot(x, y, z) || 1;
  return {
    lat: Array.from(r.lat),
    lon: Array.from(r.lon),
    name: r.names,
    center: [(Math.asin(z / n) * 180) / Math.PI, (Math.atan2(y, x) * 180) / Math.PI] as [number, number],
  };
}

export function lossLayers(
  r: Results,
  L: Lattice,
  unit: string,
  metric: string,
  scenario: string,
  horizon: string,
  assetId: string | null,
  topIds: string[],
): Record<string, GlobeLayer> {
  const bands = r.assets(TOTAL, metric, scenario, horizon);
  const loss = bands.map((b) => b.central);
  const lossPct = bands.map((b, i) => (r.value[i] > 0 ? (b.central / r.value[i]) * 100 : 0));
  const eal = metric === "eal";
  const labels = lossPct.map((p, i) =>
    eal ? `${p.toFixed(2)}% of value a year, ${money(loss[i], unit)}` : `${p.toFixed(1)}% of value, ${money(loss[i], unit)}`,
  );
  const word = METRIC_TITLES[metric];
  const scen = SCENARIO_NAMES[scenario];
  const base = { lat: r.lat, lon: r.lon, L, field: loss, holdings: lossPct, labels, scale: LOSS_SCALE };
  const caption = "Shade: losses near holdings, added up. Points: every holding.";
  const top = new Set(topIds);
  const focus = assetId ? (r.index.get(assetId) ?? null) : null;
  const dash = layer({ ...base, title: `${word}, ${scen} ${horizon}`, caption });
  return {
    Dashboard: dash,
    Assets: layer({
      ...base,
      title: `Top 15 Holdings by ${word}`,
      caption: "Larger points: the 15 holdings in the concentration chart. Shade: losses near holdings.",
      emphasis: r.ids.map((id) => top.has(id)),
    }),
    "Asset Detail": layer({
      ...base,
      title: focus !== null ? r.names[focus] : "Asset Detail",
      caption: `${word}, ${scen} ${horizon}. The globe turns to the selected holding.`,
      focus,
    }),
    Method: {
      ...layer({ ...base, field: null, title: `${r.ids.length} Holdings`, caption: `${r.base.name}, ${money(r.totalValue, unit)} in total.` }),
      scale: ["", ""],
    },
  };
}

export function creditLayer(
  r: Results,
  L: Lattice,
  loans: LifetimeLoan[],
  scenario: string,
  transitionName: string,
  excluded: Set<string>,
): GlobeLayer {
  const cur = new Map<string, LifetimeLoan>();
  const ref = new Map<string, LifetimeLoan>();
  for (const l of loans) {
    if (l.scenario === scenario) cur.set(l.id, l);
    else if (l.scenario === TODAY_CLIMATE) ref.set(l.id, l);
  }
  const el = r.ids.map((id) => (excluded.has(id) ? NaN : (cur.get(id)?.lifetimeEl ?? NaN)));
  const bps = r.ids.map((id) => {
    const l = cur.get(id);
    return l && l.eadToday > 0 && !excluded.has(id) ? (l.lifetimeEl / l.eadToday) * 1e4 : 0;
  });
  const rise = r.ids.map((id) =>
    excluded.has(id) ? -Infinity : (cur.get(id)?.lifetimeEl ?? 0) - (ref.get(id)?.lifetimeEl ?? 0),
  );
  const driving = new Set(
    r.ids
      .map((id, i) => [id, rise[i]] as const)
      .sort((a, b) => b[1] - a[1])
      .slice(0, 12)
      .map(([id]) => id),
  );
  const labels = r.ids.map((id, i) => {
    if (excluded.has(id)) return "Flagged, excluded from credit totals";
    const l = cur.get(id);
    return l ? `Lifetime loss ${Math.round(bps[i]).toLocaleString("en-US")} bps, default ${(l.lifetimePd * 100).toFixed(0)}% before repayment` : "";
  });
  return layer({
    title: `Lifetime Expected Credit Loss, ${SCENARIO_NAMES[scenario]} with ${transitionName}`,
    caption: "Shade: lifetime loss on loans near each place. Larger points: the 12 loans driving the change.",
    lat: r.lat,
    lon: r.lon,
    L,
    field: el,
    holdings: bps,
    labels,
    scale: LOSS_SCALE,
    emphasis: r.ids.map((id) => driving.has(id)),
  });
}

export function heatLayer(r: Results, L: Lattice, base: Base, scenario: string): GlobeLayer | null {
  const h = base.heat?.assets;
  if (!h) return null;
  const aid = col<string>(h, "asset_id");
  const sc = col<string>(h, "scenario");
  const hr = col<string>(h, "horizon");
  const mt = col<string>(h, "metric");
  const v = num(h, "central");
  let last = "";
  for (let i = 0; i < h.n; i++) if (sc[i] === scenario && mt[i] === "cdd_change_pct" && hr[i] > last) last = hr[i];
  if (!last) return null;
  const sum = new Float64Array(r.ids.length);
  const cnt = new Float64Array(r.ids.length);
  for (let i = 0; i < h.n; i++) {
    if (sc[i] !== scenario || hr[i] !== last || mt[i] !== "cdd_change_pct") continue;
    const j = r.index.get(aid[i]);
    if (j === undefined || !Number.isFinite(v[i])) continue;
    sum[j] += v[i];
    cnt[j] += 1;
  }
  const cdd = Array.from(sum, (s, j) => (cnt[j] ? s / cnt[j] : NaN));
  return layer({
    title: `Cooling Demand Change, ${SCENARIO_NAMES[scenario]} ${last}`,
    caption: "Shade: average change in degree days above 18 °C near holdings.",
    lat: r.lat,
    lon: r.lon,
    L,
    field: cdd,
    holdings: cdd,
    labels: cdd.map((c) => (Number.isFinite(c) ? `Cooling demand ${c >= 0 ? "+" : "−"}${Math.abs(c).toFixed(0)}% by ${last}` : "")),
    scale: ["Smaller rise", "Larger rise"],
    mode: "mean",
  });
}

export function reviewLayer(r: Results, L: Lattice, variant: Variant): GlobeLayer {
  const q = variant.quality;
  const qi = new Map(col<string>(q, "asset_id").map((id, i) => [id, i]));
  const worst = num(q, "worst_pct");
  const chronic = col<string>(q, "chronic_status");
  const flagged = r.ids.map((id) => r.flagged.has(id));
  const w = r.ids.map((id) => worst[qi.get(id) ?? -1] ?? NaN);
  return layer({
    title: `Flagged for Review: ${flagged.filter(Boolean).length} Holdings`,
    caption: "Shade and larger points: flagged holdings by their highest annual loss. Hollow: passes.",
    lat: r.lat,
    lon: r.lon,
    L,
    field: w.map((x, i) => (flagged[i] ? x : NaN)),
    holdings: w.map((x, i) => (flagged[i] ? x : 0)),
    labels: r.ids.map((id, i) =>
      flagged[i]
        ? `Highest annual loss ${(w[i] || 0).toFixed(1)}%, ${chronic[qi.get(id) ?? -1] === "critical" ? "chronic flooding" : "loss above threshold"}`
        : "Passes the loss and flooding checks",
    ),
    scale: ["Lower", "Higher annual loss"],
    mode: "mean",
    emphasis: flagged,
  });
}
