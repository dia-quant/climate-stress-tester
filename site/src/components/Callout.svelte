<script lang="ts">
  let { title, points, actions = [], calm = false }: { title: string; points: string[]; actions?: string[]; calm?: boolean } = $props();
</script>

<div class="callout" class:calm>
  <h3>{title}</h3>
  {#if points.length}<ul>{#each points as p}<li>{p}</li>{/each}</ul>{/if}
  {#if actions.length}
    <h4>What Would Firm This Up</h4>
    <ul>{#each actions as a}<li>{a}</li>{/each}</ul>
  {/if}
</div>

<style>
  .callout {
    border-left: 3px solid var(--critical);
    background: rgba(255, 122, 107, 0.07);
    border-radius: 0 var(--r-tile) var(--r-tile) 0;
    padding: 14px 18px;
    margin-top: 14px;
  }
  .callout.calm {
    border-left-color: var(--accent);
    background: rgba(168, 213, 226, 0.06);
  }
  h3 {
    font-size: var(--t-md);
    margin-bottom: 8px;
  }
  h4 {
    font-size: var(--t-xs);
    font-weight: 600;
    color: var(--ink-2);
    margin: 12px 0 4px;
  }
  ul {
    margin: 0;
    padding-left: 18px;
    font-size: var(--t-sm);
    line-height: 1.55;
  }
</style>
