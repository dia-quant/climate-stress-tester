<script lang="ts">
  import Chart from "../components/Chart.svelte";
  import KpiRows from "../components/KpiRows.svelte";
  import Ledger, { type Cell } from "../components/Ledger.svelte";
  import Legend from "../components/Legend.svelte";
  import Panel from "../components/Panel.svelte";
  import Segmented from "../components/Segmented.svelte";
  import SegBar from "../components/SegBar.svelte";
  import TableView from "../components/TableView.svelte";
  import Term from "../components/Term.svelte";
  import Tiles from "../components/Tiles.svelte";
  import { CONSTANT_BOOK_END, creditRows, lifetime, portfolioLifetime, resolveModel, TODAY_CLIMATE } from "../lib/credit";
  import { col, num } from "../lib/frame";
  import { money, signed } from "../lib/format";
  import { HAZARD_COLOURS, SCENARIO_COLOURS, sourceRanges, trajectory, type TrajectoryPoint } from "../lib/plots";
  import { DAMAGE_HAZARDS, HAZARD_NAMES, METRIC_TITLES, pct, SCENARIO_NAMES, TOTAL } from "../lib/results";
  import { app } from "../lib/state.svelte";
  import { NONE } from "../lib/transition";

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

  // Key findings: the physical trend, where the loss sits, and what drives the credit loss.
  const times = (a: number, b: number) => (b > 0 ? a / b : NaN);
  const xfmt = (x: number) => (x >= 10 ? x.toFixed(0) : x.toFixed(1));
  const trend = $derived(times(sel.central, r.total(TOTAL, u.metric, "baseline", "baseline").central));
  const baseMoney = $derived(r.total(TOTAL, u.metric, "baseline", "baseline").central);
  const leader = $derived.by(() => {
    const total = exposed.reduce((s, [, c]) => s + c, 0);
    const [i, c] = [...exposed].sort((a, b) => b[1] - a[1])[0] ?? [-1, 0];
    return i < 0 ? null : { name: r.names[i], share: total ? (c / total) * 100 : 0 };
  });
  const topHazard = $derived([...byHazard].sort((a, b) => b.now - a.now)[0]);
  const credit = $derived.by(() => {
    const c = app.credit;
    const a = app.assumptions;
    const ctx = app.ctx;
    if (!c || !a || !ctx) return null;
    // Lifetime loss in three steps: today's climate without a carbon price (ordinary credit risk), then the
    // scenario's climate change, then the carbon transition on top.
    const total = c.lifetime.get(u.scenario)?.lifetimeElBps ?? NaN;
    const plain = c.lifetime.get(TODAY_CLIMATE)?.lifetimeElBps ?? NaN; // the today's-climate path has no transition
    let physicalOnly = total;
    if (u.transition !== NONE) {
      const model = resolveModel(ctx, a, NONE, u.carbonModel);
      const { loans } = lifetime(ctx, creditRows(ctx, a, NONE, model), a, NONE, model);
      physicalOnly = portfolioLifetime(loans, app.excluded).get(u.scenario)?.lifetimeElBps ?? NaN;
    }
    return {
      total,
      plain,
      transition: total - physicalOnly,
      physical: physicalOnly - plain,
      money: c.lifetime.get(u.scenario)?.lifetimeEl ?? NaN,
      name: app.meta!.transitions[u.transition].replace("NGFS ", ""),
    };
  });
  const bps = (v: number) => Math.round(v).toLocaleString("en-US");
  const adds = (v: number) => (Math.round(v) >= 0 ? `adds ${bps(v)}` : `takes off ${bps(-v)}`);

  const names = { ...SCENARIO_NAMES };
  const legend = [
    { label: "SSP2-4.5", color: SCENARIO_COLOURS.ssp245 },
    { label: "SSP5-8.5", color: SCENARIO_COLOURS.ssp585 },
  ];
</script>

<Panel title="Key Findings" aside="{scen} {u.horizon}" icon="spark">
  <ol class="findings">
    <li>
      <strong>
        {#if !Number.isFinite(trend)}Losses appear by {u.horizon} where there are none today.
        {:else if trend >= 1.1}{isEal ? "Losses" : "Event losses"} grow {xfmt(trend)}× by {u.horizon}.
        {:else if trend <= 0.9}{isEal ? "Losses" : "Event losses"} fall by {u.horizon}.
        {:else}{isEal ? "Losses" : "Event losses"} barely change by {u.horizon}.{/if}
      </strong>
      Under <Term k={u.scenario} />,
      {#if isEal}<Term k="eal">expected annual loss</Term>{:else}a <Term k={u.metric === "loss_rp100" ? "rp100" : "rp250"}
          >{u.metric === "loss_rp100" ? "1-in-100" : "1-in-250"} year event</Term
        >{/if} goes from {basePct.central.toFixed(2)}% of portfolio value today ({money(baseMoney, unit)}) to
      {selPct.central.toFixed(2)}% in {u.horizon} ({money(sel.central, unit)}). Across climate models, damage curves and flood
      defences it could be anywhere from {selPct.combinedLow.toFixed(2)}% to {selPct.combinedHigh.toFixed(2)}%.
    </li>
    <li>
      <strong>
        {#if exposed.length <= 10}Only {exposed.length} of {r.ids.length} holdings face any loss.
        {:else if top10 >= 50}Ten plants carry {top10.toFixed(0)}% of the loss.
        {:else}The loss is spread across {exposed.length} plants.{/if}
      </strong>
      {#if exposed.length > 10}{exposed.length} of {r.ids.length} holdings face any loss and the ten most exposed carry
        {top10.toFixed(0)}%.{/if}
      {#if leader}{leader.name} alone is {leader.share.toFixed(0)}%.{/if}
      {#if hzTotal > 0}{HAZARD_NAMES[topHazard.h]} causes {((topHazard.now / hzTotal) * 100).toFixed(0)}% of it.{/if}
      {#if r.flagged.size}{r.flagged.size} {r.flagged.size === 1 ? "asset" : "assets"}
        <Term k="flagged">flagged for review</Term>{#if flaggedShare >= 0.005}{" "}{r.flagged.size === 1 ? "accounts" : "account"} for
          {(flaggedShare * 100).toFixed(0)}% of the loss{/if}; check {r.flagged.size === 1 ? "it" : "them"} before relying on the
        totals.{#if !u.includeFlagged}{" "}The credit finding below leaves them out.{/if}{/if}
    </li>
    {#if credit && Number.isFinite(credit.total)}
      <li>
        <strong>
          {#if Math.abs(credit.transition) + Math.abs(credit.physical) < 0.1 * credit.total}Climate adds little to the credit loss.
          {:else if credit.transition > credit.physical}The carbon transition, not physical damage, drives the climate part of the credit loss.
          {:else}Physical climate change, not the carbon transition, drives the climate part of the credit loss.{/if}
        </strong>
        {u.loanBook === "constant" ? `Staying lent to these plants to ${CONSTANT_BOOK_END}` : "Over the loans' life"}, lenders can expect to lose
        <Term k="bps">{bps(credit.total)} bps</Term> ({(credit.total / 100).toFixed(1)}% of the money lent, {money(credit.money, unit)}). About
        {bps(credit.plain)} bps is ordinary credit risk at today's climate with no carbon price;
        {#if u.transition === NONE}no <Term k="transition">transition</Term> scenario is selected, and{:else}the
          {credit.name} <Term k="transition">transition</Term> {adds(credit.transition)} and{/if}
        {scen} climate change {adds(credit.physical)}. Details in the Credit tab.
      </li>
    {/if}
  </ol>
</Panel>

<Panel title="Numbers at a Glance" aside={word} icon="gauge">
  <KpiRows
    rows={[
      {
        label: isEal ? `[[eal|Annual loss]] (${unit})` : `[[${u.metric === "loss_rp100" ? "rp100" : "rp250"}|Event loss]] (${unit})`,
        icon: "loss",
        value: money(sel.central),
        note:
          (isEal ? "Per year, central estimate" : "Sum over assets: upper bound") +
          (Number.isFinite(trend) ? `; ${xfmt(trend)}× today's ${money(baseMoney)}` : ""),
      },
      {
        label: "Share of value",
        icon: "pct",
        value: `${selPct.central.toFixed(2)}%`,
        note:
          `${signed(selPct.central - basePct.central, 2, " [[pp|pp]]")} vs. today` +
          (isEal && selPct.central > 0 ? `; the portfolio's whole value every ${Math.round(100 / selPct.central).toLocaleString("en-US")} years` : "") +
          (flaggedShare >= 0.005 ? `; ${(flaggedShare * 100).toFixed(0)}% from flagged assets` : ""),
      },
      {
        label: "[[uncertainty|Range, all sources]]",
        icon: "range",
        value: `${selPct.combinedLow.toFixed(2)}–${selPct.combinedHigh.toFixed(2)}%`,
        note:
          selPct.combinedLow > 0
            ? `High end ${xfmt(selPct.combinedHigh / selPct.combinedLow)}× the low: treat the central figure as indicative`
            : null,
      },
      {
        label: "Assets with loss",
        icon: "pin",
        value: `${exposed.length} / ${r.ids.length}`,
        note: `Top 10 carry ${top10.toFixed(0)}%${top10 >= 50 ? ": a few sites drive the result" : ""}`,
      },
      {
        label: "[[flagged|Flagged for review]]",
        icon: "flag",
        value: `${r.flagged.size}`,
        note: r.flagged.size ? "Check them in Review & Data Quality before relying on totals" : "None",
      },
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
          key: "[[work_loss|Work Hours Lost]]",
          value: heat.wl ? signed(heat.wl.central, 1, " pp") : "n/a",
          note: heat.wl ? `Change to ${heat.wlH}, models ${signed(heat.wl.low, 1, " pp")} to ${signed(heat.wl.high, 1, " pp")}` : "No data for this horizon",
        },
        {
          key: "[[cdd|Cooling Demand]]",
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
  }
  .sub.gap {
    margin-top: 10px;
  }
  .row {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 8px 16px;
  }
  /* A faint glow behind the plot, tinted by the leading series (the reference's chart backdrops). */
  .glow {
    border-radius: var(--r-tile);
    background: linear-gradient(to top, color-mix(in srgb, var(--glow) 6%, transparent), transparent 55%);
  }
  :global(.panel .note) {
    margin: 0;
  }
  .findings {
    margin: 0;
    padding: 0;
    list-style: none;
    display: grid;
    gap: 14px;
    counter-reset: f;
  }
  .findings li {
    counter-increment: f;
    position: relative;
    padding-left: 34px;
    font-size: var(--t-sm);
    line-height: 1.6;
    color: var(--ink-2);
  }
  .findings li::before {
    content: counter(f);
    position: absolute;
    left: 0;
    top: 1px;
    width: 22px;
    height: 22px;
    border-radius: 50%;
    display: grid;
    place-items: center;
    font-size: var(--t-xs);
    font-weight: 600;
    color: var(--on-accent);
    background: var(--accent);
  }
  .findings strong {
    display: block;
    color: var(--ink);
    font-family: var(--display);
    font-size: var(--t-md);
    font-weight: 600;
    line-height: 1.4;
    margin-bottom: 2px;
  }
</style>
