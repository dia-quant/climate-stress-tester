<script lang="ts">
  let { headers, rows, summary = "Table view" }: { headers: string[]; rows: (string | number)[][]; summary?: string } = $props();
</script>

<details>
  <summary>{summary}</summary>
  <!-- A region that can scroll sideways must take focus so keyboard users can scroll it (WCAG 2.1.1). -->
<!-- svelte-ignore a11y_no_noninteractive_tabindex -->
<div class="scroll" tabindex="0" role="region" aria-label={summary}>
    <table>
      <thead><tr>{#each headers as h}<th scope="col">{h}</th>{/each}</tr></thead>
      <tbody>
        {#each rows as r}<tr>{#each r as c, i}{#if i === 0}<th scope="row">{c}</th>{:else}<td>{c}</td>{/if}{/each}</tr>{/each}
      </tbody>
    </table>
  </div>
</details>

<style>
  details {
    margin-top: 10px;
    border: 1px solid var(--line);
    border-radius: var(--r-control);
  }
  summary {
    cursor: pointer;
    padding: 9px 12px;
    font-size: var(--t-sm);
    color: var(--ink-2);
  }
  summary:hover {
    color: var(--ink);
  }
  .scroll {
    overflow-x: auto;
    padding: 0 12px 10px;
  }
  table {
    border-collapse: collapse;
    font-size: var(--t-xs);
    width: 100%;
  }
  th,
  td {
    text-align: right;
    padding: 5px 0 5px 12px;
    border-bottom: 1px solid var(--line);
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
    font-weight: 400;
  }
  th:first-child {
    text-align: left;
    padding-left: 0;
  }
  thead th {
    color: var(--ink-2);
    font-weight: 600;
  }
</style>
