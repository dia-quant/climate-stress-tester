<script lang="ts">
  import { plain } from "../lib/rich";
  import Rich from "./Rich.svelte";
  export interface Tile {
    key: string;
    value: string;
    note?: string;
    alert?: boolean;
  }
  let { items }: { items: Tile[] } = $props();
  // Value size: as large as possible (up to 28px) while the set's longest value fits its tile, sized as if that
  // value had at least 9 characters, so tiles of the same width show numbers at the same size site-wide.
  const longest = $derived(Math.max(9, ...items.map((t) => t.value.length)));
</script>

<div class="tiles" style="--tv: min(28px, calc(100cqi / {(0.6 * longest).toFixed(2)}))">
  {#each items as t (plain(t.key))}
    <div class="tile" class:alert={t.alert}>
      <div class="k"><Rich text={t.key} /></div>
      <div class="vw"><div class="v num">{t.value}</div></div>
      <div class="n"><Rich text={t.note ?? ""} /></div>
    </div>
  {/each}
</div>

<style>
  .tiles {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    gap: 12px;
  }
  /* Label, value and note sit on shared rows (subgrid), so values line up across a row. */
  .tile {
    background: var(--raised);
    border: 1px solid var(--rule);
    border-radius: var(--r-tile);
    padding: 12px 14px;
    display: grid;
    grid-row: span 3;
    grid-template-rows: subgrid;
    row-gap: 0;
    min-width: 0;
  }
  .tile.alert {
    border-color: color-mix(in srgb, var(--critical) 70%, transparent);
  }
  .k {
    font-family: var(--display);
    font-weight: 600;
    font-size: var(--t-sm);
    color: var(--ink-2);
    line-height: 1.3;
  }
  .vw {
    container-type: inline-size;
    align-self: end;
    min-width: 0;
  }
  .v {
    font-family: var(--display);
    font-size: var(--tv, 28px);
    font-weight: 500;
    margin: 8px 0 4px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    line-height: 1.15;
  }
  .alert .v {
    color: var(--critical);
  }
  .n {
    font-size: var(--t-xs);
    color: var(--ink-2);
  }
  @media (max-width: 640px) {
    .tiles {
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
    }
    .tile {
      padding: 10px 12px;
    }
  }
</style>
