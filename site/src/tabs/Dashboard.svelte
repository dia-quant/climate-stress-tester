<script lang="ts">
  import Chart from "../components/Chart.svelte";
  import KpiRows from "../components/KpiRows.svelte";
  import Ledger, { type Cell } from "../components/Ledger.svelte";
  import Legend from "../components/Legend.svelte";
  import Panel from "../components/Panel.svelte";
  import Segmented from "../components/Segmented.svelte";
  import SegBar from "../components/SegBar.svelte";
  import TableView from "../components/TableView.svelte";
  import Tiles from "../components/Tiles.svelte";
  import { col, num } from "../lib/frame";
  import { money, signed } from "../lib/format";
  import { HAZARD_COLOURS, SCENARIO_COLOURS, sourceRanges, trajectory, type TrajectoryPoint } from "../lib/plots";
  import { DAMAGE_HAZARDS, HAZARD_NAMES, METRIC_TITLES, pct, SCENARIO_NAMES, TOTAL } from "../lib/results";
  import { app } from "../lib/state.svelte";

  const u = app.ui;
  const r = $derived(app.results!);
  const unit = $derived(app.base!.currency);
  const isEal = $derived(u.metric === "eal");
  const word = $derived(METRIC_TITLES[u.metric]);
  const scen = $derived(SCENARIO_NAMES[u.scenario]);

  const sel = $derived(r.total(TOTAL, u.metric, u.scenario, u.horizon));
  const selPct = $derived(pct(sel, r.totalValue));
  const basePct = $derived(pct(r.total(TOTAL, u.metric, "baseline", "baseline"), r.totalValue));
  const flaggedShare = $derived(sel.central > 0 ? sel.underReview / sel.central : 0);
  const bands = $derived(r.assets(TOTAL, u.metric, u.scenario, u.horizon));
  const exposed = $derived(bands.map((b, i) => [i, b.central] as const).filter(([, c]) => c > 0));
  const top10 = $derived.by(() => {
    const total = exposed.reduce((s, [, c]) => s + c, 0);
    const t = [...exposed].sort((a, b) => b[1] - a[1]).slice(0, 10).reduce((s, [, c]) => s + c, 0);
    return total ? (t / total) * 100 : 0;
  });

  // Loss breakdown by hazard
  const byHazard = $derived(
    DAMAGE_HAZARDS.map((h) => ({
      h,
      now: r.total(h, u.metric, u.scenario, u.horizon).central,
      today: r.total(h, u.metric, "baseline", "baseline").central,
    })),
  );
  const hzTotal = $derived(byHazard.reduce((s, x) => s + x.now, 0));
  const sources = $derived.by(() => {
    const labels: Record<string, string> = {
      climate: "Climate Models",
      vulnerability: "Damage Curves",
      protection: "Flood Defences",
      combined: "All Sources",
    };
    const rows = r.sources(u.scenario, u.horizon, u.metric);
    return ["climate", "vulnerability", "protection", "combined"]
      .map((s) => rows.find((x) => x.source === s))
      .filter((x) => x && Number.isFinite(x.central))
      .map((x) => ({
        label: labels[x!.source],
        low: (x!.low / r.totalValue) * 100,
        central: (x!.central / r.totalValue) * 100,
        high: (x!.high / r.totalValue) * 100,
      }));
  });

  // Most exposed assets
  const ledger = $derived.by(() => {
    const order = bands.map((b, i) => [i, b.central] as const).sort((a, b) => b[1] - a[1]);
    const lossTotal = order.reduce((s, [, c]) => s + c, 0);
    const shown = order.slice(0, 14);
    const rest = order.slice(14);
    const rows: Cell[][] = shown.map(([i, c]) => [
      { text: r.names[i] },
      `${((c / r.value[i]) * 100).toFixed(2)}%`,
      `${lossTotal ? ((c / lossTotal) * 100).toFixed(1) : "0.0"}%`,
    ]);
    if (rest.length)
      rows.push([
        { text: `Other ${rest.length} assets`, muted: true },
        "",
        `${lossTotal ? ((rest.reduce((s, [, c]) => s + c, 0) / lossTotal) * 100).toFixed(1) : "0.0"}%`,
      ]);
    const flagged = shown.map(([i], n) => (r.flagged.has(r.ids[i]) ? n : -1)).filter((n) => n >= 0);
    return { rows, flagged };
  });

  // Over time
  const traj = $derived.by((): TrajectoryPoint[] => {
    const t = r.trajectory(TOTAL, u.metric);
    const base = t.find((x) => x.scenario === "baseline")!.band;
    const band = u.band;
    const out: TrajectoryPoint[] = [];
    for (const s of ["ssp245", "ssp585"]) {
      out.push({ scenario: s, x: "Today", central: base.central, low: band === "combined" ? base.combinedLow : base.low, high: band === "combined" ? base.combinedHigh : base.high });
      for (const p of t.filter((x) => x.scenario === s).sort((a, b) => a.horizon.localeCompare(b.horizon)))
        out.push({
          scenario: s,
          x: p.horizon,
          central: p.band.central,
          low: band === "combined" ? p.band.combinedLow : p.band.low,
          high: band === "combined" ? p.band.combinedHigh : p.band.high,
        });
    }
    return out;
  });

  // Heat
  const heat = $derived.by(() => {
    const h = app.base!.heat;
    if (!h) return null;
    const t = h.totals;
    const sc = col<string>(t, "scenario"), hr = col<string>(t, "horizon"), mt = col<string>(t, "metric");
    const [lo, ce, hi] = ["low", "central", "high"].map((c) => num(t, c));
    const find = (s: string, ho: string, m: string) => {
      for (let i = 0; i < t.n; i++) if (sc[i] === s && hr[i] === ho && mt[i] === m) return { low: lo[i], central: ce[i], high: hi[i] };
      return null;
    };
    const wlHorizons = [...new Set(hr.filter((x, i) => sc[i] === u.scenario && mt[i] === "work_loss_change_pp"))].sort();
    const wlH = wlHorizons.includes(u.horizon) ? u.horizon : wlHorizons.at(-1) ?? u.horizon;
    const wl = find(u.scenario, wlH, "work_loss_change_pp");
    const cdd = find(u.scenario, u.horizon, "cdd_change_pct");
    const points: TrajectoryPoint[] = [];
    for (const s of ["ssp245", "ssp585"]) {
      points.push({ scenario: s, x: "Today", central: 0, low: 0, high: 0 });
      for (let i = 0; i < t.n; i++) if (sc[i] === s && mt[i] === "cdd_change_pct") points.push({ scenario: s, x: hr[i], central: ce[i], low: lo[i], high: hi[i] });
    }
    return { wl, wlH, cdd, points };
  });

  const names = { ...SCENARIO_NAMES };
  const legend = [
    { label: "SSP2-4.5", color: SCENARIO_COLOURS.ssp245 },
    { label: "SSP5-8.5", color: SCENARIO_COLOURS.ssp585 },
  ];
</script>

<Panel title="Numbers at a Glance" aside={word} icon="gauge">
  <KpiRows
    rows={[
      {
        label: `${isEal ? "Annual" : "Event"} loss (${unit})`,
        icon: "loss",
        value: money(sel.central),
        note: isEal ? "Per year, central estimate" : "Sum over assets: upper bound",
      },
      {
        label: "Share of value",
        icon: "pct",
        value: `${selPct.central.toFixed(2)}%`,
        note: `${signed(selPct.central - basePct.central, 2, " pp")} vs. today${flaggedShare >= 0.005 ? `, ${(flaggedShare * 100).toFixed(0)}% from flagged assets` : ""}`,
      },
      { label: "Range, all sources", icon: "range", value: `${selPct.combinedLow.toFixed(2)}–${selPct.combinedHigh.toFixed(2)}%` },
      { label: "Assets with loss", icon: "pin", value: `${exposed.length} / ${r.ids.length}`, note: `Top 10 carry ${top10.toFixed(0)}%` },
      { label: "Flagged for review", icon: "flag", value: `${r.flagged.size}` },
    ]}
  />
</Panel>

<Panel title="Loss Breakdown" aside="{scen} {u.horizon}" icon="layers">
  <h3 class="sub">By Hazard</h3>
  <SegBar parts={byHazard.map((x) => ({ label: HAZARD_NAMES[x.h], share: hzTotal ? x.now / hzTotal : 0, color: HAZARD_COLOURS[x.h] }))} />
  <Ledger
    caption="Loss by hazard"
    headers={["Hazard", "% of Loss", "Today", u.horizon]}
    numeric={[1, 2, 3]}
    rows={byHazard.map((x) => [
      { text: HAZARD_NAMES[x.h], swatch: HAZARD_COLOURS[x.h] },
      `${hzTotal ? ((x.now / hzTotal) * 100).toFixed(0) : 0}%`,
      `${((x.today / r.totalValue) * 100).toFixed(3)}%`,
      `${((x.now / r.totalValue) * 100).toFixed(3)}%`,
    ])}
  />
  <p class="note">Today and future columns: loss as % of portfolio value.</p>
  <h3 class="sub gap">Where the Uncertainty Comes From</h3>
  <Chart label="Range of portfolio loss when each assumption varies" height={46 * sources.length + 36} make={(w) => sourceRanges(sources, w)} />
  <p class="note">% of portfolio value. Each bar varies one assumption; the white tick is the central estimate.</p>
</Panel>

<Panel title="Most Exposed Assets" aside={word} icon="list">
  <Ledger caption="Most exposed assets" headers={["Asset", "% of Value", "% of Loss"]} numeric={[1, 2]} rows={ledger.rows} flagged={ledger.flagged} tight />
  <p class="note">Red: flagged for review.</p>
</Panel>

<Panel title="{word} Over Time" aside="% of portfolio value" icon="trend">
  <div class="row">
    <Legend items={legend} />
    <Segmented label="Shaded range" hideLabel bind:value={u.band} options={[["combined", "All Sources"], ["climate", "Climate Models Only"]]} />
  </div>
  <div class="glow" style="--glow:{SCENARIO_COLOURS.ssp585}">
    <Chart label="{word} as % of portfolio value over time, by scenario" make={(w) => trajectory(traj, w, { names, yLabel: "% of value per year" })} />
  </div>
  <TableView
    headers={["Scenario", "Horizon", "Central", "Low", "High"]}
    rows={traj.map((p) => [names[p.scenario], p.x, `${p.central.toFixed(3)}%`, `${p.low.toFixed(3)}%`, `${p.high.toFixed(3)}%`])}
  />
</Panel>

<Panel title="Heat" aside="Operating cost pressure" icon="thermo">
  {#if heat}
    <Tiles
      items={[
        {
          key: "Work Hours Lost",
          value: heat.wl ? signed(heat.wl.central, 1, " pp") : "n/a",
          note: heat.wl ? `Change to ${heat.wlH}, models ${signed(heat.wl.low, 1, " pp")} to ${signed(heat.wl.high, 1, " pp")}` : "No data for this horizon",
        },
        {
          key: "Cooling Demand",
          value: heat.cdd ? signed(heat.cdd.central, 0, "%") : "n/a",
          note: heat.cdd ? `Change to ${u.horizon}, models ${signed(heat.cdd.low, 0, "%")} to ${signed(heat.cdd.high, 0, "%")}` : "No data for this horizon",
        },
      ]}
    />
    <Legend items={legend} />
    <Chart label="Change in cooling demand over time, by scenario" height={250} make={(w) => trajectory(heat.points, w, { names, height: 250, yLabel: "Cooling demand change (%)" })} />
    <p class="note">
      Changes are measured against each climate model's own historical run and value-weighted. Work hours assume un-cooled
      conditions. Details in the Heat tab.
    </p>
  {:else}
    <p class="note">No heat results.</p>
  {/if}
</Panel>

<style>
  .sub {
    font-size: var(--t-sm);
    font-weight: 600;
    margin: 0 0 4px;
  }
  .sub.gap {
    margin-top: 22px;
  }
  .row {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 8px 16px;
    margin-bottom: 8px;
  }
  /* A faint glow behind the plot, tinted by the leading series (the reference's chart backdrops). */
  .glow {
    border-radius: var(--r-tile);
    background: linear-gradient(to top, color-mix(in srgb, var(--glow) 6%, transparent), transparent 55%);
  }
  :global(.panel .note) {
    margin: 8px 0 0;
  }
</style>
