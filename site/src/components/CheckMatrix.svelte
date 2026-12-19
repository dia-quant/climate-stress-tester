<script lang="ts">
  import { revealCells } from "../lib/reveal";
  const SEVERITY: Record<string, number> = { ok: 0, info: 1, warning: 2, critical: 3 };
  // One row per asset, one column per check; each cell carries its status colour and a text label.
  let {
    columns,
    rows,
    caption,
  }: {
    columns: { key: string; title: string; description: string }[];
    rows: { name: string; flagged: boolean; cells: { status: string; label: string }[] }[];
    caption: string;
  } = $props();
</script>

<!-- svelte-ignore a11y_no_noninteractive_tabindex -->
<div class="scroll" tabindex="0" role="group" aria-label={caption} use:revealCells>
  <table>
    <caption class="visually-hidden">{caption}</caption>
    <thead>
      <tr>
        <th scope="col" class="name">Asset</th>
        {#each columns as c}<th scope="col" title={c.description}>{c.title}</th>{/each}
      </tr>
    </thead>
    <tbody>
      {#each rows as r}
        <tr>
          <th scope="row" class="name" class:flagged={r.flagged}>{r.name}</th>
          {#each r.cells as cell}<td class="s-{cell.status}" data-v={SEVERITY[cell.status] ?? 0}>{cell.label}</td>{/each}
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
    min-width: 980px;
    font-size: var(--t-xs);
  }
  thead th {
    font-weight: 600;
    color: var(--ink-2);
    text-align: center;
    padding: 0 4px 6px;
    vertical-align: bottom;
  }
  .name {
    position: sticky;
    left: 0;
    z-index: 1;
    background: var(--panel);
    text-align: left;
    min-width: 150px;
    max-width: 180px;
    font-weight: 500;
    padding-right: 8px;
  }
  tbody .name {
    color: var(--ink);
    white-space: normal;
    line-height: 1.3;
  }
  tbody .name.flagged {
    color: var(--critical);
    font-weight: 600;
  }
  td {
    text-align: center;
    padding: 7px 6px;
    border-radius: 6px;
    white-space: nowrap;
  }
  .s-critical {
    background: rgba(255, 122, 107, 0.2);
    color: #ffc0b8;
  }
  .s-warning {
    background: rgba(244, 178, 106, 0.17);
    color: #f8d2a2;
  }
  .s-info {
    background: rgba(145, 152, 165, 0.12);
    color: #c6ccd6;
  }
  .s-ok {
    background: rgba(143, 214, 148, 0.1);
    color: #aee4b2;
  }
</style>
