<script lang="ts">
  import Help from "./Help.svelte";
  let {
    label,
    value = $bindable(),
    min,
    max,
    step = 1,
    format = (v: number) => String(v),
    help = "",
  }: {
    label: string;
    value: number;
    min: number;
    max: number;
    step?: number;
    format?: (v: number) => string;
    help?: string;
  } = $props();
  const id = `f-${Math.random().toString(36).slice(2, 9)}`;
  const fill = $derived(((value - min) / (max - min)) * 100);
</script>

<div class="field">
  <label for={id}>{label}</label>
  {#if help}<Help text={help} id="{id}-help" />{/if}
  <div class="row">
    <input
      {id}
      type="range"
      {min}
      {max}
      {step}
      bind:value
      aria-valuetext={format(value)}
      aria-describedby={help ? `${id}-help` : undefined}
      style="--fill:{fill}%"
    />
    <output for={id} class="num">{format(value)}</output>
  </div>
</div>

<style>
  .field {
    display: grid;
    grid-template-columns: 1fr auto;
    align-items: center;
    gap: 4px 8px;
  }
  label {
    font-size: var(--t-sm);
  }
  .row {
    grid-column: 1 / -1;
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
