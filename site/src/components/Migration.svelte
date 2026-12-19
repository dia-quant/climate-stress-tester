<script lang="ts">
  import { revealCells } from "../lib/reveal";
  // Rows: rating today. Columns: rating in the scenario. Grey: unchanged, red: downgraded, green: upgraded.
  let { grades, table, caption }: { grades: string[]; table: number[][]; caption: string } = $props();
  const top = $derived(Math.max(1, ...table.flat()));
  function style(n: number, i: number, j: number) {
    if (!n) return "";
    const a = 0.22 + 0.62 * Math.sqrt(n / top);
    const rgb = i === j ? "145,152,165" : j > i ? "255,122,107" : "143,214,148";
    return `background:rgba(${rgb},${a.toFixed(2)});color:${a > 0.55 ? "#0e1116" : "#eceef2"}`;
  }
</script>

<!-- svelte-ignore a11y_no_noninteractive_tabindex -->
<div class="scroll" tabindex="0" role="group" aria-label={caption} use:revealCells>
  <table>
    <caption class="visually-hidden">{caption}</caption>
    <thead>
      <tr>
        <td class="corner"><span class="visually-hidden">Today, then scenario</span></td>
        {#each grades as g}<th scope="col">{g}</th>{/each}
      </tr>
    </thead>
    <tbody>
      {#each grades as g, i}
        <tr>
          <th scope="row">{g}</th>
          {#each grades as _, j}
            <td style={style(table[i][j], i, j)} data-v={table[i][j]}>{table[i][j] || ""}</td>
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
    border-collapse: separate;
    border-spacing: 3px;
    width: 100%;
    table-layout: fixed;
    min-width: 300px;
  }
  th {
    font-size: var(--t-xs);
    font-weight: 600;
    color: var(--ink-2);
    padding: 4px;
  }
  tbody th {
    text-align: right;
    padding-right: 8px;
  }
  .corner {
    width: 44px;
  }
  td {
    height: 36px;
    text-align: center;
    font-size: var(--t-sm);
    border-radius: 6px;
    font-variant-numeric: tabular-nums;
  }
</style>
