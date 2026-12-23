<script lang="ts">
  // Nerd mode's map: the whole model as one top-down argument. The answer (lifetime credit loss) is at the top;
  // each line rests on the lines indented under it. Pick any step to see its maths with live numbers.
  import { children, nerd, ROOT, type MathsNode as Node } from "../lib/nerd.svelte";
  import MathsNode from "./MathsNode.svelte";

  let selected = $state(ROOT.id);
  const v = $derived(nerd.values);
</script>

{#snippet branch(n: Node, level: number)}
  <li>
    <button type="button" class="row" class:top={level === 0} aria-pressed={selected === n.id} onclick={() => (selected = n.id)} style="--level:{level}">
      <span class="t">{n.title}</span>
      <span class="h num">{v[`h_${n.id}`] ?? ""}</span>
    </button>
    {#if children(n.id).length}
      <ul>{#each children(n.id) as k (k.id)}{@render branch(k, level + 1)}{/each}</ul>
    {/if}
  </li>
{/snippet}

<div class="map">
  <p class="lead">
    Read top down: the answer first, then what it rests on. Every figure on this site is one of these steps; pick a
    step for its formulas, live numbers, symbols and sources.
  </p>
  <ul class="tree" aria-label="The model, from the answer down">{@render branch(ROOT, 0)}</ul>
  <div class="detail">{#key selected}<MathsNode id={selected} fixed />{/key}</div>
</div>

<style>
  .map {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 14px;
    min-width: 0;
  }
  .lead {
    margin: 0;
    font-size: var(--t-sm);
    color: var(--ink-2);
    line-height: 1.55;
  }
  ul {
    list-style: none;
    margin: 0;
    padding: 0;
  }
  .tree {
    border: 1px solid var(--rule);
    border-radius: var(--r-tile);
    padding: 6px;
  }
  .row {
    width: 100%;
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 12px;
    font: inherit;
    text-align: left;
    background: none;
    border: none;
    border-radius: 8px;
    color: var(--ink);
    cursor: pointer;
    padding: 6px 10px 6px calc(10px + var(--level) * 16px);
    position: relative;
  }
  .row::before {
    content: "";
    position: absolute;
    left: calc(var(--level) * 16px - 4px);
    top: 50%;
    width: 8px;
    border-top: 1px solid var(--rule);
  }
  .row.top::before {
    display: none;
  }
  .row:hover {
    background: var(--raised);
  }
  .row[aria-pressed="true"] {
    background: color-mix(in srgb, var(--accent) 14%, var(--raised));
  }
  .row[aria-pressed="true"] .t {
    color: var(--accent);
  }
  .t {
    font-size: var(--t-sm);
  }
  .row.top .t {
    font-weight: 600;
    font-size: var(--t-md);
  }
  .h {
    font-size: var(--t-xs);
    color: var(--ink-2);
    text-align: right;
    max-width: 50%;
  }
  .row[aria-pressed="true"] .h {
    color: var(--ink);
  }
  .detail {
    padding: 14px 16px 16px;
    border-radius: var(--r-tile);
    background: color-mix(in srgb, var(--accent) 5%, var(--raised));
    border: 1px dashed color-mix(in srgb, var(--accent) 40%, var(--rule));
    min-width: 0;
  }
</style>
