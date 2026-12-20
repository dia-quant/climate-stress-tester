<script lang="ts">
  import { sliderPoints } from "../lib/impact";
  import type { Ui } from "../lib/state.svelte";
  import AssumptionTip from "./AssumptionTip.svelte";
  let {
    label,
    value = $bindable(),
    min,
    max,
    step = 1,
    format = (v: number) => String(v),
    explain = "",
    sweep,
  }: {
    label: string;
    value: number;
    min: number;
    max: number;
    step?: number;
    format?: (v: number) => string;
    explain?: string;
    sweep?: keyof Ui;
  } = $props();
  const id = `f-${Math.random().toString(36).slice(2, 9)}`;
  const fill = $derived(((value - min) / (max - min)) * 100);
  let head = $state<HTMLElement>();
</script>

<div class="field">
  <div class="head" class:explained={!!explain} bind:this={head}>
    <label for={id}>{label}</label>
    {#if explain}<AssumptionTip
        k={explain}
        name={label}
        zone={head}
        sweep={sweep ? { key: sweep, values: sliderPoints(min, max, step, value), label: (v) => `at ${format(Number(v))}` } : undefined}
      />{/if}
  </div>
  <div class="row">
    <input
      {id}
      type="range"
      {min}
      {max}
      {step}
      bind:value
      aria-valuetext={format(value)}
      style="--fill:{fill}%"
    />
    <output for={id} class="num">{format(value)}</output>
  </div>
</div>

<style>
  .field {
    display: grid;
    gap: 4px;
  }
  label {
    font-size: var(--t-sm);
  }
  .row {
    display: grid;
    grid-template-columns: 1fr 52px;
    align-items: center;
    gap: 10px;
  }
  output {
    font-size: var(--t-sm);
    text-align: right;
    color: var(--ink);
  }
  input[type="range"] {
    -webkit-appearance: none;
    appearance: none;
    width: 100%;
    height: 24px;
    background: transparent;
    margin: 0;
  }
  input[type="range"]::-webkit-slider-runnable-track {
    height: 4px;
    border-radius: 2px;
    background: linear-gradient(to right, var(--accent) var(--fill), var(--rule) var(--fill));
  }
  input[type="range"]::-moz-range-track {
    height: 4px;
    border-radius: 2px;
    background: linear-gradient(to right, var(--accent) var(--fill), var(--rule) var(--fill));
  }
  input[type="range"]::-webkit-slider-thumb {
    -webkit-appearance: none;
    width: 16px;
    height: 16px;
    margin-top: -6px;
    border-radius: 50%;
    background: var(--ink);
    border: 3px solid var(--night);
    box-shadow: 0 0 0 1px var(--rule);
  }
  input[type="range"]::-moz-range-thumb {
    width: 12px;
    height: 12px;
    border-radius: 50%;
    background: var(--ink);
    border: 3px solid var(--night);
  }
</style>
