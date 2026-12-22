<script lang="ts">
  import Chart from "../components/Chart.svelte";
  import DataTable from "../components/DataTable.svelte";
  import Ledger from "../components/Ledger.svelte";
  import Panel from "../components/Panel.svelte";
  import { col, num } from "../lib/frame";
  import { concentration } from "../lib/plots";
  import { COASTAL, METRIC_TITLES, RIVERINE, TOTAL, WIND } from "../lib/results";
  import { app } from "../lib/state.svelte";

  const u = app.ui;
  const r = $derived(app.results!);
  const unit = $derived(app.base!.currency);
  const word = $derived(METRIC_TITLES[u.metric]);
  const bands = $derived(r.assets(TOTAL, u.metric, u.scenario, u.horizon));
  const order = $derived(bands.map((b, i) => [i, b.central] as const).sort((a, b) => b[1] - a[1]).map(([i]) => i));
  const top15 = $derived(order.slice(0, 15));
  const country = $derived(r.column<string | null>("country"));

  const conc = $derived(
    top15.map((i) => ({ name: r.names[i], value: bands[i].central / 1e6, flagged: r.flagged.has(r.ids[i]) })),
  );
  const byHazard = $derived.by(() => {
    const h = [COASTAL, RIVERINE, WIND].map((hz) => r.assets(hz, u.metric, u.scenario, u.horizon));
    return top15.map((i) => [
      { text: r.names[i] },
      ...h.map((b) => `${((b[i].central / r.value[i]) * 100).toFixed(2)}%`),
    ]);
  });

  type Row = Record<string, unknown> & {
    id: string;
    name: string;
    country: string;
    value: number;
    loss: number;
    pct: number;
    lo: number;
    hi: number;
    clo: number;
    chi: number;
    flagged: boolean;
  };
  const table = $derived(
    r.ids.map((id, i): Row => {
      const b = bands[i];
      const v = r.value[i];
      const p = (x: number) => (v > 0 ? (x / v) * 100 : 0);
      return {
        id,
        name: r.names[i],
        country: country[i] ?? "",
        value: v,
        loss: b.central,
        pct: p(b.central),
        lo: p(b.low),
        hi: p(b.high),
        clo: p(b.combinedLow),
        chi: p(b.combinedHigh),
        flagged: r.flagged.has(id),
      };
    }),
  );
  const f0 = (v: unknown) => Math.round(v as number).toLocaleString("en-US");
  const f2 = (v: unknown) => (v as number).toFixed(2);

  // The full per-asset results, as the Streamlit app's download.
  function download() {
    const a = app.variant!.assets;
    const ids = col<string>(a, "asset_id");
    const cols = ["hazard", "scenario", "horizon", "metric"].map((c) => col<string>(a, c));
    const nums = ["low", "central", "high", "combined_low", "combined_high"].map((c) => num(a, c));
    const names = new Map(r.ids.map((id, i) => [id, [r.names[i], country[i] ?? ""]]));
    const q = (s: string) => (/[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s);
    const lines = ["asset_id,name,country,hazard,scenario,horizon,metric,low,central,high,combined_low,combined_high"];
    for (let i = 0; i < a.n; i++) {
      const [nm, ct] = names.get(ids[i]) ?? ["", ""];
      lines.push([q(ids[i]), q(nm), q(ct), ...cols.map((c) => c[i]), ...nums.map((c) => (Number.isFinite(c[i]) ? c[i] : ""))].join(","));
    }
    const url = URL.createObjectURL(new Blob([lines.join("\n")], { type: "text/csv" }));
    const link = Object.assign(document.createElement("a"), { href: url, download: `stress_test_results_${app.base!.slug}.csv` });
    link.click();
    URL.revokeObjectURL(url);
  }
</script>

<Panel maths={["concentration"]} title="Concentration" aside="{word}, {unit} millions" icon="bars">
  <Chart label="Top 15 holdings by {word}, {unit} millions" height={Math.max(260, 26 * conc.length + 40)} make={(w) => concentration(conc, w, { unit })} />
  <p class="note">Red: flagged for review.</p>
</Panel>

<Panel maths={["damage"]} title="By Hazard, Top Assets" aside="% of value" icon="layers">
  <Ledger caption="Loss by hazard for the top 15 holdings" headers={["Asset", "Coastal", "Riverine", "Wind"]} numeric={[1, 2, 3]} rows={byHazard} tight />
</Panel>

<Panel maths={["eal", "flags"]} title="All Assets" aside={word} icon="list">
  <DataTable
    caption="All holdings"
    rows={table}
    searchKeys={["name", "id", "country"]}
    initialSort={{ key: "loss", desc: true }}
    flagged={(x) => x.flagged}
    columns={[
      { key: "name", label: "Name" },
      { key: "id", label: "Asset ID" },
      { key: "country", label: "Country" },
      { key: "value", label: `Value (${unit})`, numeric: true, format: f0 },
      { key: "loss", label: `Loss (${unit})`, numeric: true, format: f0 },
      { key: "pct", label: "Loss (% of Value)", numeric: true, format: f2 },
      { key: "lo", label: "Climate Low (%)", numeric: true, format: f2 },
      { key: "hi", label: "Climate High (%)", numeric: true, format: f2 },
      { key: "clo", label: "All-Source Low (%)", numeric: true, format: f2 },
      { key: "chi", label: "All-Source High (%)", numeric: true, format: f2 },
    ]}
  />
  <p class="note">Red: flagged for review.</p>
  <button type="button" class="download" onclick={download}>Download all results (CSV)</button>
</Panel>

<style>
  .download {
    margin-top: 12px;
    background: var(--raised);
    border: 1px solid var(--rule);
    border-radius: 999px;
    padding: 8px 14px;
    cursor: pointer;
    font-size: var(--t-sm);
  }
  .download:hover {
    border-color: var(--accent);
  }
</style>
