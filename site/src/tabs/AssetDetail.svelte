<script lang="ts">
  import Callout from "../components/Callout.svelte";
  import Chart from "../components/Chart.svelte";
  import Chip from "../components/Chip.svelte";
  import HeatTable from "../components/HeatTable.svelte";
  import Legend from "../components/Legend.svelte";
  import Panel from "../components/Panel.svelte";
  import Select from "../components/Select.svelte";
  import Tiles from "../components/Tiles.svelte";
  import { TODAY_CLIMATE } from "../lib/credit";
  import { col, num, rows } from "../lib/frame";
  import { money, share } from "../lib/format";
  import { interp } from "../lib/num";
  import { BASELINE, depthCurves, SCENARIO_COLOURS } from "../lib/plots";
  import { COASTAL, DAMAGE_HAZARDS, HAZARD_NAMES, METRIC_TITLES, RIVERINE, SCENARIO_NAMES, TOTAL, WIND } from "../lib/results";
  import { app } from "../lib/state.svelte";

  const u = app.ui;
  const meta = $derived(app.meta!);
  const r = $derived(app.results!);
  const base = $derived(app.base!);
  const variant = $derived(app.variant!);
  const unit = $derived(base.currency);
  const scen = $derived(SCENARIO_NAMES[u.scenario]);

  // Default: the holding with the largest loss in the current view.
  const defaultId = $derived.by(() => {
    const b = r.assets(TOTAL, u.metric, u.scenario, u.horizon);
    let best = 0;
    b.forEach((x, i) => (x.central > b[best].central ? (best = i) : null));
    return r.ids[best];
  });
  let picked = $state<string>("");
  $effect(() => {
    if (!picked || !r.index.has(picked)) picked = u.assetId && r.index.has(u.assetId) ? u.assetId : defaultId;
  });
  $effect(() => {
    if (picked) u.assetId = picked;
  });
  const id = $derived(picked || defaultId);
  const i = $derived(r.index.get(id)!);
  const row = $derived(r.portfolioRows[i] as Record<string, unknown>);
  const value = $derived(r.value[i]);
  const flagged = $derived(r.flagged.has(id));
  const options = $derived(r.ids.map((a, k): [string, string] => [a, `${r.names[k]} (${a})`]).sort((x, y) => x[1].localeCompare(y[1])));

  const assetPct = (s: string, h: string, m: string, hz = TOTAL) => (r.assets(hz, m, s, h)[i].central / value) * 100;

  // Defences
  const protection = $derived(new Map(rows<{ asset_id: string; hazard: string; protection_rp: number | null }>(variant.protection).map((p) => [`${p.asset_id}|${p.hazard}`, p.protection_rp])));
  const effective = $derived(new Map(variant.designDepths.rows.map((d) => [`${d.asset_id}|${d.hazard}|${d.key}`, d.rp])));
  const depthIndex = $derived(new Map(base.depths.rows.map((d) => [`${d.asset_id}|${d.hazard}|${d.key}`, d])));
  const dominant = $derived(
    [...DAMAGE_HAZARDS].sort((a, b) => r.assets(b, "eal", u.scenario, u.horizon)[i].central - r.assets(a, "eal", u.scenario, u.horizon)[i].central)[0],
  );
  const defenceTile = $derived.by(() => {
    if (dominant === WIND) {
      return { key: "1-in-100 Year Storm", value: `${assetPct(u.scenario, u.horizon, "loss_rp100", WIND).toFixed(0)}% damage`, note: "Cyclone wind: share of value, no defence model" };
    }
    const design = protection.get(`${id}|${dominant}`);
    const eff = effective.get(`${id}|${dominant}|${u.scenario}|${u.horizon}`);
    return {
      key: "Defences Hold To (Years)",
      value: design == null || !Number.isFinite(design) ? "None" : `1-in-${Math.round(design).toLocaleString("en-US")} → ${eff == null ? "–" : Math.round(eff).toLocaleString("en-US")}`,
      note: `${HAZARD_NAMES[dominant]}: design → ${u.horizon} (model median)`,
    };
  });
  const explain = $derived(variant.explain[`${u.scenario}|${u.horizon}`]?.[r.index.get(id)!] ?? { headline: "", points: [], actions: [] });

  // Checks
  const checks = $derived.by(() => {
    const q = variant.quality;
    const k = col<string>(q, "asset_id").indexOf(id);
    return Object.entries(meta.checks).map(([key, c]) => ({
      title: c.title,
      status: col<string>(q, `${key}_status`)[k] ?? "info",
      label: col<string>(q, `${key}_label`)[k] ?? "",
    }));
  });

  // Credit
  const credit = $derived.by(() => {
    const c = app.credit!;
    const today = c.rows.find((x) => x.id === id && x.scenario === "baseline");
    const fut = c.rows.find((x) => x.id === id && x.scenario === u.scenario && x.horizon === u.horizon);
    const life = c.loans.find((l) => l.id === id && l.scenario === u.scenario);
    const ref = c.loans.find((l) => l.id === id && l.scenario === TODAY_CLIMATE);
    if (!today || !fut || !life || !ref) return null;
    const ratio = (x: number) => (!Number.isFinite(x) ? "n/a" : x < 0 ? "below 0×" : x > 10 ? ">10×" : `${x.toFixed(2)}×`);
    const live = fut.outstanding;
    const loanToday = today.ead;
    const volume = u.outputResponse !== "fixed";
    return [
      {
        key: "Lifetime Expected Loss",
        value: money(life.lifetimeEl, unit),
        note:
          loanToday > 0
            ? `${Math.round((life.lifetimeEl / loanToday) * 1e4).toLocaleString("en-US")} bps of the loan; default probability ${share(life.lifetimePd)}; today's climate ${money(ref.lifetimeEl, unit)}`
            : "No loan outstanding",
        alert: life.lifetimeEl > 1.5 * ref.lifetimeEl,
      },
      {
        key: "Climate-Adjusted Rating",
        value: `${today.grade} → ${life.worstGrade}`,
        note: `Today → worst before repayment; lowest DSCR ${ratio(life.minDscr)}; repaid ${Math.ceil(life.maturity)}`,
        alert: life.worstGrade !== today.grade,
      },
      {
        key: `DSCR 1-in-100 Year, ${u.horizon}`,
        value: live ? ratio(fut.dscrEvent) : "Repaid",
        note: `Today ${ratio(today.dscrEvent)}${live ? `; average year ${ratio(fut.dscr)}` : ""}`,
        alert: live && fut.dscrEvent < 1,
      },
      {
        key: `LTV After Haircut, ${u.horizon}`,
        value: live ? (Number.isFinite(fut.ltv) ? share(fut.ltv) : "∞") : "Repaid",
        note: `Haircut ${fut.haircutPct.toFixed(1)}% of value`,
        alert: live && fut.ltv > 0.8,
      },
      {
        key: "Downtime",
        value: `${fut.downtimeDays.toFixed(1)} d/yr`,
        note: `Flood ${fut.floodDays.toFixed(1)}; heat and drought ${fut.chronicDays.toFixed(1)}`,
      },
      {
        key: "Transition Cost",
        value: money(fut.transitionCost, unit),
        note:
          `A year; carbon ${money(fut.carbonCost, unit)} on ${((fut.loan.emissions * fut.utilisation) / 1e6).toFixed(2)} MtCO2` +
          (volume && fut.loan.fuel ? (fut.retired ? "; retired" : `; output ${share(fut.utilisation)} of today`) : ""),
      },
    ];
  });

  // Depth curves
  const depthPanels = $derived(
    [RIVERINE, COASTAL].map((hz) => {
      const design = protection.get(`${id}|${hz}`) ?? null;
      const today = depthIndex.get(`${id}|${hz}|baseline|baseline`)?.mid ?? null;
      const future = depthIndex.get(`${id}|${hz}|${u.scenario}|${u.horizon}`) ?? null;
      const anchor = hz === COASTAL ? depthIndex.get(`${id}|${hz}|baseline|baseline`) : depthIndex.get(`${id}|${hz}|${u.scenario}|${meta.horizons[0]}`);
      let designDepth: number | null = null;
      if (design != null && Number.isFinite(design) && design <= meta.returnPeriods.at(-1)! && anchor) {
        const v = interp(Math.log(design), meta.returnPeriods.map(Math.log), anchor.mid.map((x) => Math.max(x ?? 0, 0)));
        designDepth = v || null;
      }
      const any = [today, future?.lo, future?.hi].some((a) => a?.some((x) => (x ?? 0) > 0));
      return { hz, design, today, future, designDepth, any };
    }),
  );

  // Heat
  const heat = $derived.by(() => {
    const h = base.heat?.assets;
    if (!h) return null;
    const aid = col<string>(h, "asset_id"), sc = col<string>(h, "scenario"), hr = col<string>(h, "horizon"), mt = col<string>(h, "metric");
    const v = num(h, "central");
    const get = (s: string, ho: string, m: string) => {
      for (let k = 0; k < h.n; k++) if (aid[k] === id && sc[k] === s && hr[k] === ho && mt[k] === m) return v[k];
      return NaN;
    };
    const wlLast = [...new Set(hr.filter((_, k) => mt[k] === "work_loss_change_pp"))].sort().at(-1) ?? "2050";
    const today = get("baseline", "baseline", "work_loss_pct");
    if (!Number.isFinite(today)) return null;
    return [
      { key: "Work Hours Lost Today", value: `${today.toFixed(1)}%`, note: "Un-cooled conditions" },
      { key: `Change by ${wlLast}`, value: Number.isFinite(get(u.scenario, wlLast, "work_loss_change_pp")) ? `${get(u.scenario, wlLast, "work_loss_change_pp") >= 0 ? "+" : "−"}${Math.abs(get(u.scenario, wlLast, "work_loss_change_pp")).toFixed(1)} pp` : "n/a", note: "Model median" },
      { key: `Cooling Demand ${u.horizon}`, value: Number.isFinite(get(u.scenario, u.horizon, "cdd_change_pct")) ? `${get(u.scenario, u.horizon, "cdd_change_pct") >= 0 ? "+" : "−"}${Math.abs(get(u.scenario, u.horizon, "cdd_change_pct")).toFixed(0)}%` : "n/a", note: "Change in degree days" },
    ];
  });

  const horizons = $derived(meta.horizons);
</script>

<div class="picker">
  <Select label="Asset" bind:value={picked} options={options} />
</div>

<Panel maths={["eal", "event"]} title={r.names[i]} aside="{(row.country as string) || (row.region as string)}, {String(row.asset_type ?? '').replace(/^\w/, (c) => c.toUpperCase())}" icon="pin">
  <div class="facts">
    {#if flagged}<span class="flag">Flagged for Review</span>{:else}<Chip status="ok" label="Within Normal Range" />{/if}
    <Chip status="info" label="Value: {money(value, unit)}" />
    <Chip status="info" label="Floor Height: {Number(row.elevation_m ?? 0).toFixed(1)} m" />
    <Chip status="info" label="Damageable Share: {Math.round(Number(row.structure_share ?? 1) * 100)}%" />
  </div>
  <Tiles
    items={[
      { key: "Annual Loss Today", value: `${assetPct("baseline", "baseline", "eal").toFixed(2)}%`, note: "% of value per year" },
      { key: `Annual Loss ${scen} ${u.horizon}`, value: `${assetPct(u.scenario, u.horizon, "eal").toFixed(2)}%`, note: "% of value per year", alert: assetPct(u.scenario, u.horizon, "eal") > 5 },
      { key: "1-in-100 Year Loss", value: `${assetPct(u.scenario, u.horizon, "loss_rp100").toFixed(1)}%`, note: `% of value, ${scen} ${u.horizon}` },
      defenceTile,
    ]}
  />
  <Callout title={flagged ? "Why This Asset Is Flagged" : explain.headline} points={explain.points} actions={flagged ? explain.actions : []} calm={!flagged} />
</Panel>

<Panel maths={["eal", "uncertainty"]} title="Loss by Horizon" aside="% of value, {scen}" icon="grid">
  <HeatTable
    caption="Loss as % of value by metric (rows) and horizon (columns)"
    rows={["eal", "loss_rp100", "loss_rp250"].map((m) => METRIC_TITLES[m])}
    cols={["Today", ...horizons]}
    values={["eal", "loss_rp100", "loss_rp250"].map((m) => [assetPct("baseline", "baseline", m), ...horizons.map((h) => assetPct(u.scenario, h, m))])}
    format={(v) => `${v.toFixed(2)}%`}
  />
  <p class="note">Shading compares horizons within each row: brighter is larger. Event-loss rows show the damage from a single flood of that rarity.</p>
</Panel>

<Panel maths={["flags"]} title="Checks" icon="check">
  <ul class="checks">
    {#each checks as c}
      <li><span>{c.title}</span><Chip status={c.status} label={c.label} /></li>
    {/each}
  </ul>
</Panel>

<Panel maths={["dscr", "lgd"]} title="Credit" aside="{scen} {u.horizon}, {meta.transitions[u.transition]}" icon="coin">
  {#if credit}<Tiles items={credit} />{:else}<p class="note">No credit result for this asset.</p>{/if}
</Panel>

{#each depthPanels as d (d.hz)}
  <Panel
    maths={["defences", "damage"]}
    title="{HAZARD_NAMES[d.hz]} Depth"
    aside={d.design == null || !Number.isFinite(d.design) ? "No defences" : `Designed for 1-in-${Math.round(d.design).toLocaleString("en-US")}`}
    icon="drop"
  >
    {#if !d.any}
      <p class="empty">No {HAZARD_NAMES[d.hz].toLowerCase()} at this location, today or in any scenario.</p>
    {:else}
      <Legend items={[{ label: `${scen} ${u.horizon}`, color: SCENARIO_COLOURS[u.scenario] }, { label: "Today", color: BASELINE }]} />
      <Chart
        label="{HAZARD_NAMES[d.hz]} depth by return period at {r.names[i]}"
        height={280}
        make={(w) =>
          depthCurves(meta.returnPeriods, d.today, d.future, w, {
            scenarioColour: SCENARIO_COLOURS[u.scenario],
            designDepth: d.designDepth,
            floor: Number(row.elevation_m ?? 0),
            futureLabel: `${scen} ${u.horizon}`,
          })}
      />
      <p class="note">Where the scenario line crosses the design depth is the new, more frequent flood the defence can no longer hold back.</p>
    {/if}
  </Panel>
{/each}

{#if heat}
  <Panel maths={["downtime", "heat"]} title="Heat" aside={scen} icon="thermo">
    <Tiles items={heat} />
  </Panel>
{/if}

<style>
  .picker {
    max-width: 420px;
  }
  .facts {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin: -4px 0 16px;
    align-items: center;
  }
  .flag {
    color: var(--critical);
    font-weight: 600;
    font-size: var(--t-md);
    margin-right: 4px;
  }
  .checks {
    list-style: none;
    margin: 0;
    padding: 0;
  }
  .checks li {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    padding: 9px 0;
    border-bottom: 1px solid var(--line);
    font-size: var(--t-sm);
  }
  .checks li:last-child {
    border-bottom: none;
  }
  .empty {
    color: var(--ink-2);
    text-align: center;
    padding: 36px 0;
    margin: 0;
  }
</style>
