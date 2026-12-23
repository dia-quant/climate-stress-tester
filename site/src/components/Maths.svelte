<script lang="ts">
  // The maths behind one panel (nerd mode): one block per step it uses.
  import MathsNode from "./MathsNode.svelte";
  let { ids, fixed = false }: { ids: string[]; fixed?: boolean } = $props();
</script>

<div class="maths" role="group" aria-label="The maths behind this panel">
  <p class="kicker">The Maths</p>
  {#each ids as id, i (id)}
    {#if i}<hr />{/if}
    <MathsNode {id} {fixed} />
  {/each}
</div>

<style>
  .maths {
    margin-top: 6px;
    padding: 14px 16px 16px;
    border-radius: var(--r-tile);
    background: color-mix(in srgb, var(--accent) 5%, var(--raised));
    border: 1px dashed color-mix(in srgb, var(--accent) 40%, var(--rule));
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 10px;
    min-width: 0;
  }
  .kicker {
    margin: 0;
    font-size: 10.5px;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--accent);
  }
  hr {
    width: 100%;
    border: none;
    border-top: 1px solid var(--rule);
    margin: 6px 0;
  }
</style>
