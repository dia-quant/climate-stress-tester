<script lang="ts">
  import Help from "./Help.svelte";
  let {
    label,
    value = $bindable(),
    options,
    help = "",
  }: { label: string; value: string; options: [string, string][]; help?: string } = $props();
  const id = `f-${Math.random().toString(36).slice(2, 9)}`;
</script>

<div class="field">
  <label for={id}>{label}</label>
  {#if help}<Help text={help} id="{id}-help" />{/if}
  <select {id} bind:value aria-describedby={help ? `${id}-help` : undefined}>
    {#each options as [v, text]}<option value={v}>{text}</option>{/each}
  </select>
</div>

<style>
  .field {
    display: grid;
    grid-template-columns: 1fr auto;
    align-items: center;
    gap: 6px 8px;
  }
  label {
    font-size: var(--t-sm);
    color: var(--ink);
  }
  select {
    grid-column: 1 / -1;
    width: 100%;
    min-width: 0;
    appearance: none;
    background: var(--raised)
      url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 12 12'%3E%3Cpath d='M2.5 4.5 6 8l3.5-3.5' fill='none' stroke='%238d97a8' stroke-width='1.5'/%3E%3C/svg%3E")
      no-repeat right 10px center / 12px;
    color: var(--ink);
    border: 1px solid var(--rule);
    border-radius: var(--r-control);
    padding: 9px 32px 9px 11px;
    font: inherit;
    font-size: var(--t-sm);
    text-overflow: ellipsis;
  }
  select:hover {
    border-color: color-mix(in srgb, var(--accent) 50%, var(--rule));
  }
</style>
