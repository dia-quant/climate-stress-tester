<script lang="ts">
  // Nerd mode's maths blocks and map, fetched the first time nerd mode is on (normal visits download none of it).
  let { ids = [], map = false, fixed = false }: { ids?: string[]; map?: boolean; fixed?: boolean } = $props();
</script>

{#if map}
  {#await import("./MathsMap.svelte")}
    <p class="wait">Loading the maths…</p>
  {:then mod}
    <mod.default />
  {/await}
{:else}
  {#await import("./Maths.svelte")}
    <p class="wait">Loading the maths…</p>
  {:then mod}
    <mod.default {ids} {fixed} />
  {/await}
{/if}

<style>
  .wait {
    margin: 0;
    font-size: var(--t-xs);
    color: var(--ink-2);
  }
</style>
