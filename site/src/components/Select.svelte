<script lang="ts">
  import type { Ui } from "../lib/state.svelte";
  import AssumptionTip from "./AssumptionTip.svelte";
  let {
    label,
    value = $bindable(),
    options,
    explain = "",
    sweep,
  }: { label: string; value: string; options: [string, string][]; explain?: string; sweep?: keyof Ui } = $props();
  const id = `f-${Math.random().toString(36).slice(2, 9)}`;
  let head = $state<HTMLElement>();
  const names = $derived(new Map(options));
</script>

<div class="field">
  <div class="head" class:explained={!!explain} bind:this={head}>
    <label for={id}>{label}</label>
    {#if explain}<AssumptionTip
        k={explain}
        name={label}
        zone={head}
        sweep={sweep ? { key: sweep, values: options.map(([v]) => v), label: (v) => names.get(String(v)) ?? String(v) } : undefined}
      />{/if}
  </div>
  <select {id} bind:value>
    {#each options as [v, text]}<option value={v}>{text}</option>{/each}
  </select>
</div>

<style>
  .field {
    display: grid;
    gap: 6px;
  }
  label {
    font-size: var(--t-sm);
    color: var(--ink);
  }
  select {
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
