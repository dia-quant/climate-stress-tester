<script lang="ts" generics="T extends Record<string, unknown>">
  import { untrack } from "svelte";
  // A sortable, searchable table. Column headers are buttons that announce the sort (aria-sort).
  interface Column {
    key: keyof T & string;
    label: string;
    numeric?: boolean;
    format?: (v: unknown, row: T) => string;
  }
  let {
    rows,
    columns,
    caption,
    searchKeys = [],
    initialSort,
    flagged = () => false,
  }: {
    rows: T[];
    columns: Column[];
    caption: string;
    searchKeys?: (keyof T & string)[];
    initialSort?: { key: keyof T & string; desc: boolean };
    flagged?: (row: T) => boolean;
  } = $props();

  // The initial sort is read once; after that the reader's choice holds.
  let sortKey = $state<string>(untrack(() => initialSort?.key ?? columns[0].key));
  let desc = $state(untrack(() => initialSort?.desc ?? false));
  let query = $state("");
  let limit = $state(25);
  const id = `dt-${Math.random().toString(36).slice(2, 9)}`;

  const shown = $derived.by(() => {
    const q = query.trim().toLowerCase();
    const list = q ? rows.filter((r) => searchKeys.some((k) => String(r[k] ?? "").toLowerCase().includes(q))) : [...rows];
    list.sort((a, b) => {
      const x = a[sortKey], y = b[sortKey];
      const c = typeof x === "number" && typeof y === "number" ? x - y : String(x ?? "").localeCompare(String(y ?? ""));
      return desc ? -c : c;
    });
    return list;
  });

  function sortBy(key: string) {
    if (sortKey === key) desc = !desc;
    else {
      sortKey = key;
      desc = !!columns.find((c) => c.key === key)?.numeric;
    }
  }
  const fmt = (c: Column, r: T) => (c.format ? c.format(r[c.key], r) : String(r[c.key] ?? ""));
</script>

<div class="tools">
  {#if searchKeys.length}
    <label for="{id}-q" class="visually-hidden">Search {caption}</label>
    <input id="{id}-q" type="search" placeholder="Search by name, ID or country" bind:value={query} />
  {/if}
  <p class="count" role="status">{shown.length} of {rows.length}</p>
</div>
<!-- svelte-ignore a11y_no_noninteractive_tabindex -->
<div class="scroll" tabindex="0" role="region" aria-label={caption}>
  <table>
    <caption class="visually-hidden">{caption}. Column headers sort the table.</caption>
    <thead>
      <tr>
        {#each columns as c}
          <th scope="col" class:numc={c.numeric} aria-sort={sortKey === c.key ? (desc ? "descending" : "ascending") : "none"}>
            <button type="button" onclick={() => sortBy(c.key)}>
              {c.label}<span class="arrow" aria-hidden="true">{sortKey === c.key ? (desc ? "↓" : "↑") : ""}</span>
            </button>
          </th>
        {/each}
      </tr>
    </thead>
    <tbody>
      {#each shown.slice(0, limit) as r}
        <tr class:flagged={flagged(r)}>
          {#each columns as c, i}
            {#if i === 0}<th scope="row">{fmt(c, r)}</th>{:else}<td class:numc={c.numeric}>{fmt(c, r)}</td>{/if}
          {/each}
        </tr>
      {/each}
    </tbody>
  </table>
</div>
{#if shown.length > limit}
  <button type="button" class="more" onclick={() => (limit += 50)}>Show {Math.min(50, shown.length - limit)} more</button>
{/if}

<style>
  .tools {
    display: flex;
    gap: 12px;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 8px;
  }
  input[type="search"] {
    flex: 1;
    max-width: 320px;
    background: var(--raised);
    border: 1px solid var(--rule);
    border-radius: var(--r-control);
    padding: 8px 11px;
    color: var(--ink);
    font: inherit;
    font-size: var(--t-sm);
  }
  .count {
    margin: 0;
    font-size: var(--t-xs);
    color: var(--ink-2);
  }
  .scroll {
    overflow-x: auto;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    font-size: var(--t-sm);
    min-width: 720px;
  }
  th,
  td {
    text-align: left;
    padding: 7px 12px 7px 0;
    border-bottom: 1px solid var(--line);
    font-weight: 400;
    white-space: nowrap;
  }
  thead th {
    border-bottom: 1px solid var(--rule);
  }
  thead button {
    background: none;
    border: none;
    padding: 0;
    cursor: pointer;
    font-weight: 600;
    font-size: var(--t-xs);
    color: var(--ink-2);
    display: inline-flex;
    gap: 4px;
  }
  thead button:hover {
    color: var(--ink);
  }
  .numc {
    text-align: right;
    font-variant-numeric: tabular-nums;
  }
  .numc button {
    flex-direction: row-reverse;
  }
  .arrow {
    width: 10px;
  }
  tr.flagged > * {
    color: var(--critical);
  }
  .more {
    margin-top: 10px;
    background: var(--raised);
    border: 1px solid var(--rule);
    border-radius: 999px;
    padding: 7px 14px;
    cursor: pointer;
    font-size: var(--t-sm);
  }
</style>
