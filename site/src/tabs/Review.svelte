<script lang="ts">
  import CheckMatrix from "../components/CheckMatrix.svelte";
  import Chip from "../components/Chip.svelte";
  import Ledger, { type Cell } from "../components/Ledger.svelte";
  import Panel from "../components/Panel.svelte";
  import Tiles from "../components/Tiles.svelte";
  import { rows } from "../lib/frame";
  import { COASTAL, RIVERINE } from "../lib/results";
  import { HAZARD_COLOURS } from "../lib/plots";
  import { app } from "../lib/state.svelte";

  const REVIEW_EAL_PCT = 5;
  const meta = $derived(app.meta!);
  const r = $derived(app.results!);
  const variant = $derived(app.variant!);
  type Q = Record<string, string | number> & { asset_id: string; name: string; issues: number; severity: number; worst_pct: number };
  const q = $derived(rows<Q>(variant.quality));
  const n = $derived(q.length);
  const nFlagged = $derived(r.flagged.size);
  const nGaps = $derived(q.filter((x) => x.coverage_status !== "ok").length);
  const nSpread = $derived(q.filter((x) => x.spread_status === "warning").length);
  const nDefault = $derived(q.filter((x) => x.defences_status !== "ok").length);
  const nClean = $derived(q.filter((x) => x.issues === 0).length);
  const checks = $derived(Object.entries(meta.checks).map(([key, c]) => ({ key, ...c })));
  const matrixRows = (list: Q[]) =>
    list.map((x) => ({
      name: String(x.name),
      flagged: r.flagged.has(x.asset_id),
      cells: checks.map((c) => ({ status: String(x[`${c.key}_status`]), label: String(x[`${c.key}_label`]) })),
    }));
  const issues = $derived(q.filter((x) => x.issues > 0));
  const CAP = 25;
  let showAll = $state(false);

  // Flood defences used
  const bins: [number, number, string][] = [
    [0, 10, "Up to 1-in-10"],
    [10, 50, "1-in-10 to 1-in-50"],
    [50, 100, "1-in-50 to 1-in-100"],
    [100, 500, "1-in-100 to 1-in-500"],
    [500, Infinity, "Above 1-in-500"],
  ];
  const defences = $derived.by(() => {
    const pr = rows<{ hazard: string; protection_rp: number | null }>(variant.protection);
    const counts = Object.fromEntries(
      [RIVERINE, COASTAL].map((h) => {
        const vals = pr.filter((p) => p.hazard === h).map((p) => p.protection_rp);
        return [h, [vals.filter((v) => v == null || !Number.isFinite(v)).length, ...bins.map(([lo, hi]) => vals.filter((v) => v != null && v > lo && v <= hi).length)]];
      }),
    );
    const top = Math.max(1, ...Object.values(counts).flat());
    return ["None Assumed", ...bins.map((b) => b[2])].map((label, i): Cell[] => [
      label,
      ...[RIVERINE, COASTAL].map((h) => ({ text: String(counts[h][i]), bar: { share: counts[h][i] / top, color: HAZARD_COLOURS[h] } })),
    ]);
  });

  const flaggedList = $derived(q.filter((x) => r.flagged.has(x.asset_id)).sort((a, b) => b.worst_pct - a.worst_pct));
  const topPct = $derived(Math.max(1e-9, ...flaggedList.map((x) => x.worst_pct)));
  const review = $derived(rows<{ asset_id: string; name: string; reason: string }>(variant.review));
</script>

<Tiles
  items={[
    { key: "Flagged for Review", value: `${nFlagged}`, note: `Loss above ${REVIEW_EAL_PCT}% a year, or chronic flooding`, alert: nFlagged > 0 },
    { key: "Models Disagree", value: `${nSpread}`, note: "Climate range over 2× the central estimate" },
    { key: "Flood Data Gaps", value: `${nGaps}`, note: "Asset sits on a water cell for a hazard" },
    { key: "Defence Data", value: n ? `${Math.round((nDefault / n) * 100)}% Default` : "n/a", note: "Assets without site-specific defences", alert: n > 0 && nDefault / n > 0.5 },
    { key: "Pass All Checks", value: `${nClean} / ${n}`, note: "No critical or review items" },
  ]}
/>

<Panel maths={["flags"]} title="Check Matrix" aside="Assets with at least one issue, most severe first" icon="grid">
  <div class="legend">
    <Chip status="critical" label="Critical" /><Chip status="warning" label="Review" /><Chip status="info" label="Note" /><Chip status="ok" label="Pass" />
  </div>
  {#if issues.length}
    <CheckMatrix caption="Checks for assets with issues" columns={checks} rows={matrixRows(showAll ? q : issues.slice(0, CAP))} />
    {#if !showAll && issues.length > CAP}<p class="note">+ {issues.length - CAP} more assets with issues.</p>{/if}
  {:else}
    <p class="note">All {n} assets pass every check.</p>
  {/if}
  <p class="note">{nClean} other assets pass all checks.</p>
  <div class="buttons">
    <button type="button" onclick={() => (showAll = !showAll)} aria-pressed={showAll}>{showAll ? "Show assets with issues" : "Show all assets"}</button>
  </div>
  <details class="more">
    <summary>What Each Check Means</summary>
    <Ledger caption="What each check tests" headers={["Check", "What It Tests"]} rows={checks.map((c) => [c.title, c.description])} />
  </details>
</Panel>

<Panel maths={["defences"]} title="Flood Defences Used" aside="Number of assets" icon="shield">
  <Ledger caption="Flood defence standards in use" headers={["Standard", "Riverine", "Coastal"]} rows={defences} />
  <p class="note">
    If every asset lands in one row, the default is a single national value rather than site data. Supplying real defence
    standards is the biggest single improvement to the result.
  </p>
</Panel>

<Panel maths={["flags"]} title="Flagged Assets" aside="Highest annual loss in any scenario" icon="flag">
  {#if flaggedList.length}
    <Ledger
      caption="Flagged assets"
      headers={["Asset", "Annual Loss (Max)", "Main Reason"]}
      flagged={flaggedList.map((_, i) => i)}
      rows={flaggedList.map((x) => [
        { text: String(x.name) },
        { text: `${x.worst_pct.toFixed(1)}%`, bar: { share: x.worst_pct / topPct, color: "#ff7a6b" } },
        x.chronic_status === "critical" ? "Chronic flooding" : "Loss above threshold",
      ])}
    />
    <p class="note">Open an asset in the Asset Detail tab for a plain-English explanation and the data that would firm it up.</p>
  {:else}
    <p class="note">No assets flagged.</p>
  {/if}
</Panel>

<details class="more audit">
  <summary>Audit Detail (Raw Messages)</summary>
  <Ledger caption="Review reasons" headers={["Asset", "Reason"]} rows={review.map((x) => [x.name, x.reason])} />
  <ul class="warnings">{#each variant.warnings as w}<li>{w}</li>{/each}</ul>
</details>

<style>
  .legend {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin: -4px 0 12px;
  }
  .buttons {
    margin-top: 10px;
  }
  .buttons button {
    background: var(--raised);
    border: 1px solid var(--rule);
    border-radius: 999px;
    padding: 7px 14px;
    font-size: var(--t-sm);
    cursor: pointer;
  }
  .more {
    margin-top: 12px;
    border: 1px solid var(--line);
    border-radius: var(--r-control);
    padding: 0 12px;
  }
  .more summary {
    cursor: pointer;
    padding: 9px 0;
    font-size: var(--t-sm);
    color: var(--ink-2);
  }
  .more[open] {
    padding-bottom: 12px;
  }
  .audit {
    background: var(--panel);
    border-color: var(--rule);
    border-radius: var(--r-panel);
    padding: 4px 20px;
  }
  .warnings {
    margin: 12px 0 0;
    padding-left: 18px;
    font-size: var(--t-xs);
    color: var(--ink-2);
    line-height: 1.6;
  }
</style>
