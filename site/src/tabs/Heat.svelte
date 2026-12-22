<script lang="ts">
  import Chart from "../components/Chart.svelte";
  import Ledger from "../components/Ledger.svelte";
  import Legend from "../components/Legend.svelte";
  import Panel from "../components/Panel.svelte";
  import TableView from "../components/TableView.svelte";
  import Tiles from "../components/Tiles.svelte";
  import { rows } from "../lib/frame";
  import { money, signed } from "../lib/format";
  import { SCENARIO_COLOURS, trajectory, type TrajectoryPoint } from "../lib/plots";
  import { SCENARIO_NAMES } from "../lib/results";
  import { app } from "../lib/state.svelte";

  const u = app.ui;
  const unit = $derived(app.base!.currency);
  type H = { scenario: string; horizon: string; metric: string; low: number; central: number; high: number };
  const ht = $derived(app.base!.heat ? rows<H>(app.base!.heat.totals) : []);
  const get = (s: string, h: string, m: string) => ht.find((x) => x.scenario === s && x.horizon === h && x.metric === m);
  const lastOf = (m: string, s = u.scenario) => ht.filter((x) => x.scenario === s && x.metric === m).map((x) => x.horizon).sort().at(-1) ?? "";
  const wlLast = $derived(lastOf("work_loss_change_pp"));
  const cddLast = $derived(lastOf("cdd_change_pct"));
  const series = (m: string): TrajectoryPoint[] =>
    ["ssp245", "ssp585"].flatMap((s) => [
      { scenario: s, x: "Today", central: 0, low: 0, high: 0 },
      ...ht.filter((x) => x.scenario === s && x.metric === m).map((x) => ({ scenario: s, x: x.horizon, central: x.central, low: x.low, high: x.high })),
    ]);
  const moneyRows = $derived(ht.filter((x) => x.metric === "labour_cost_increase" || x.metric === "cooling_cost_increase"));
  const names = { ...SCENARIO_NAMES };
  const legend = [
    { label: "SSP2-4.5", color: SCENARIO_COLOURS.ssp245 },
    { label: "SSP5-8.5", color: SCENARIO_COLOURS.ssp585 },
  ];
</script>

{#if !ht.length}
  <p class="note">No heat results for this portfolio.</p>
{:else}
  <Tiles
    items={[
      { key: "[[work_loss|Work Hours Lost]] Today", value: `${get("baseline", "baseline", "work_loss_pct")?.central.toFixed(1)}%`, note: "Value-weighted, un-cooled conditions" },
      { key: `[[work_loss|Work Hours Lost]], Change to ${wlLast}`, value: signed(get(u.scenario, wlLast, "work_loss_change_pp")?.central ?? NaN, 1, " pp"), note: `${SCENARIO_NAMES[u.scenario]}, model median` },
      { key: `[[cdd|Cooling Demand]], Change to ${cddLast}`, value: signed(get(u.scenario, cddLast, "cdd_change_pct")?.central ?? NaN, 0, "%"), note: `${SCENARIO_NAMES[u.scenario]}, degree days above 18 °C` },
    ]}
  />
  {#each [["work_loss_change_pp", "Work Hours Lost to Heat Stress", " pp"], ["cdd_change_pct", "Cooling Demand", "%"]] as [m, title, suffix] (m)}
    {@const pts = series(m)}
    <Panel maths={["heat"]} {title} aside="Change vs. today, model range shaded" icon={m === "cdd_change_pct" ? "thermo" : "trend"}>
      <Legend items={legend} />
      <Chart label="{title}: change vs. today by scenario" make={(w) => trajectory(pts, w, { names, unit: suffix })} />
      <TableView
        headers={["Scenario", "Horizon", "Low", "Central", "High"]}
        rows={pts.filter((p) => p.x !== "Today").map((p) => [names[p.scenario], p.x, p.low.toFixed(2), p.central.toFixed(2), p.high.toFixed(2)])}
      />
    </Panel>
  {/each}
  <Panel maths={["heat", "downtime"]} title="Reading These Numbers" icon="info">
    <ul class="basis">
      <li>Heat does not damage assets the way floods do; it raises operating costs.</li>
      <li>Each change is measured against the same climate model's own historical run, so model bias cancels out.</li>
      <li>Work hours lost assumes outdoor or un-cooled conditions, so it overstates losses at air-conditioned sites.</li>
      <li>Work-loss data runs to {wlLast}; cooling demand runs to {cddLast}.</li>
      {#if !moneyRows.length}<li>Add annual_labour_cost or annual_cooling_cost columns to the portfolio to see these in money.</li>{/if}
    </ul>
    {#if moneyRows.length}
      <Ledger
        caption="Heat costs"
        headers={["Scenario", "Horizon", "Cost", "Central", "Range"]}
        numeric={[3, 4]}
        rows={moneyRows.map((x) => [names[x.scenario] ?? x.scenario, x.horizon, x.metric.startsWith("labour") ? "Labour" : "Cooling", money(x.central, unit), `${money(x.low, unit)} – ${money(x.high, unit)}`])}
      />
    {/if}
  </Panel>
{/if}

<style>
  .basis {
    margin: 0;
    padding-left: 18px;
    font-size: var(--t-sm);
    line-height: 1.6;
    color: var(--ink-2);
  }
</style>
