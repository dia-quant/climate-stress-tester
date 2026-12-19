<script lang="ts">
  import { revealCells } from "../lib/reveal";
  // Values shaded on one ramp, brighter = larger. scale "row": each row to its own maximum; "table": one scale.
  let {
    rows,
    cols,
    values,
    format,
    scale = "row",
    caption,
  }: {
    rows: string[];
    cols: string[];
    values: number[][];
    format: (v: number) => string;
    scale?: "row" | "table";
    caption: string;
  } = $props();
  const RAMP = ["#232833", "#2e3647", "#3e4b63", "#566785", "#7b8fb2", "#b6c6e4"];
  const all = $derived(values.flat().filter((v) => Number.isFinite(v)));
  function cell(v: number, row: number[]) {
    if (!Number.isFinite(v)) return { bg: "transparent", fg: "#9198a5" };
    const pool = scale === "row" ? row.filter(Number.isFinite) : all;
    const top = Math.max(...pool, 0) || 1;
    const i = v > 0 ? Math.min(Math.round((v / top) * (RAMP.length - 1)), RAMP.length - 1) : 0;
    return { bg: RAMP[i], fg: i >= 4 ? "#0e1116" : "#eceef2" };
  }
</script>

<!-- svelte-ignore a11y_no_noninteractive_tabindex -->
<div class="scroll" tabindex="0" role="group" aria-label={caption} use:revealCells>
  <table>
    <caption class="visually-hidden">{caption}</caption>
    <thead>
      <tr><td></td>{#each cols as c}<th scope="col">{c}</th>{/each}</tr>
    </thead>
    <tbody>
      {#each rows as label, ri}
        <tr>
          <th scope="row">{label}</th>
          {#each values[ri] as v}
            {@const c = cell(v, values[ri])}
            <td class="num" data-v={Number.isFinite(v) ? v : 0} style="background:{c.bg};color:{c.fg}">{Number.isFinite(v) ? format(v) : "–"}</td>
          {/each}
        </tr>
      {/each}
    </tbody>
  </table>
</div>

<style>
  .scroll {
    overflow-x: auto;
  }
  table {
    width: 100%;
    border-collapse: separate;
    border-spacing: 3px;
  }
  thead th {
    font-size: var(--t-xs);
    font-weight: 600;
    color: var(--ink-2);
    padding: 0 4px 6px;
    text-align: center;
    vertical-align: bottom;
  }
  tbody th {
    font-size: var(--t-xs);
    font-weight: 600;
    color: var(--ink-2);
    text-align: right;
    padding-right: 10px;
    min-width: 84px;
  }
  td.num {
    text-align: center;
    padding: 11px 4px;
    font-size: var(--t-sm);
    border-radius: 6px;
    font-variant-numeric: tabular-nums;
  }
  @media (max-width: 640px) {
    td.num {
      font-size: 12.5px;
      padding: 9px 2px;
    }
    tbody th {
      font-size: 11px;
      padding-right: 6px;
    }
  }
</style>
