<script lang="ts">
  let { items }: { items: { label: string; color: string; dashed?: boolean }[] } = $props();
</script>

<ul class="legend">
  {#each items as it (it.label)}
    <li><span class="key" class:dashed={it.dashed} style="--c:{it.color}" aria-hidden="true"></span>{it.label}</li>
  {/each}
</ul>

<style>
  .legend {
    list-style: none;
    margin: 0 0 6px;
    padding: 0;
    display: flex;
    flex-wrap: wrap;
    gap: 4px 16px;
    font-size: var(--t-xs);
    color: var(--ink-2);
  }
  li {
    display: flex;
    align-items: center;
    gap: 7px;
  }
  .key {
    width: 16px;
    height: 3px;
    border-radius: 2px;
    background: var(--c);
  }
  .key.dashed {
    background: repeating-linear-gradient(90deg, var(--c) 0 4px, transparent 4px 7px);
  }
</style>
