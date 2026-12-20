<script lang="ts" module>
  import { plain } from "../lib/rich";
  import Rich from "./Rich.svelte";
  export type Cell =
    | string
    | { text: string; swatch?: string; muted?: boolean; bar?: { share: number; color: string }; title?: string };
</script>

<script lang="ts">
  import { revealBars } from "../lib/reveal";
  let {
    headers,
    rows,
    numeric = [],
    flagged = [],
    tight = false,
    caption = "",
    minWidth = 0,
  }: {
    headers: string[];
    rows: Cell[][];
    numeric?: number[];
    flagged?: number[];
    tight?: boolean;
    caption?: string;
    minWidth?: number;
  } = $props();
  const cell = (c: Cell) => (typeof c === "string" ? { text: c } : c);
</script>

<!-- A region that can scroll sideways must take focus so keyboard users can scroll it (WCAG 2.1.1). -->
<!-- svelte-ignore a11y_no_noninteractive_tabindex -->
<div class="scroll" role="group" aria-label={caption || headers.map(plain).join(", ")} tabindex="0">
  <table class:tight style={minWidth ? `min-width:${minWidth}px` : ""} use:revealBars>
    {#if caption}<caption class="visually-hidden">{caption}</caption>{/if}
    <thead>
      <tr>
        {#each headers as h, i}<th scope="col" class:numc={numeric.includes(i)}><Rich text={h} /></th>{/each}
      </tr>
    </thead>
    <tbody>
      {#each rows as r, n}
        <tr class:flagged={flagged.includes(n)}>
          {#each r as raw, i}
            {@const c = cell(raw)}
            {#if i === 0}
              <th scope="row" class:muted={c.muted} title={c.title ?? c.text}>
                {#if c.swatch}<span class="swatch" style="background:{c.swatch}" aria-hidden="true"></span>{/if}{c.text}
              </th>
            {:else}
              <td class:numc={numeric.includes(i)} class:muted={c.muted}>
                {#if c.bar}
                  <span class="bar-cell"
                    >{#if c.bar.share > 0}<span class="bar" data-grow style="width:{Math.max(c.bar.share * 60, 0.5)}%;background:{c.bar.color}" aria-hidden="true"></span>{/if}{c.text}</span
                  >
                {:else}{c.text}{/if}
              </td>
            {/if}
          {/each}
        </tr>
      {/each}
    </tbody>
  </table>
</div>

<style>
  .scroll {
    overflow-x: auto;
    max-width: 100%;
  }
  .scroll:focus-visible {
    outline-offset: -2px;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    font-size: var(--t-sm);
  }
  th,
  td {
    text-align: left;
    padding: 8px 12px 8px 0;
    border-bottom: 1px solid var(--line);
    font-weight: 400;
    vertical-align: middle;
  }
  thead th {
    font-family: var(--display);
    font-weight: 600;
    font-size: var(--t-xs);
    color: var(--ink-2);
    border-bottom: 1px solid var(--rule);
    padding-top: 0;
    vertical-align: bottom;
  }
  th:last-child,
  td:last-child {
    padding-right: 0;
  }
  tbody tr:last-child > * {
    border-bottom: none;
  }
  td {
    white-space: nowrap;
  }
  .numc {
    text-align: right;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }
  .muted {
    color: var(--ink-2);
    font-style: italic;
  }
  tr.flagged > * {
    color: var(--critical);
  }
  tr.flagged > th {
    font-weight: 600;
  }
  .tight tbody th {
    max-width: 0;
    width: 100%;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .swatch {
    display: inline-block;
    width: 10px;
    height: 10px;
    border-radius: 50%;
    margin-right: 8px;
    vertical-align: -1px;
  }
  .bar-cell {
    display: flex;
    align-items: center;
    gap: 8px;
    white-space: nowrap;
  }
  .bar {
    transform-origin: left center;
    height: 8px;
    border-radius: 0 3px 3px 0;
    flex: 0 1 auto;
    min-width: 2px;
  }
</style>
