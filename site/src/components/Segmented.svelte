<script lang="ts">
  import AssumptionTip from "./AssumptionTip.svelte";
  let {
    label,
    value = $bindable(),
    options,
    hideLabel = false,
    explain = "",
  }: { label: string; value: string; options: [string, string][]; hideLabel?: boolean; explain?: string } = $props();
  const name = `g-${Math.random().toString(36).slice(2, 9)}`;
  let head = $state<HTMLElement>();
</script>

<fieldset>
  {#if explain && !hideLabel}
    <div class="head explained" bind:this={head}>
      <legend>{label}</legend>
      <AssumptionTip k={explain} name={label} zone={head} />
    </div>
  {:else}
    <legend class:visually-hidden={hideLabel}>{label}</legend>
  {/if}
  <div class="seg">
    {#each options as [v, text]}
      <label class:on={value === v}>
        <input type="radio" {name} value={v} bind:group={value} />
        <span>{text}</span>
      </label>
    {/each}
  </div>
</fieldset>

<style>
  fieldset {
    border: none;
    margin: 0;
    padding: 0;
    min-width: 0;
  }
  legend {
    font-size: var(--t-sm);
    margin-bottom: 6px;
    padding: 0;
  }
  .head legend {
    margin: 0;
    float: left; /* lets the legend sit in a flex row */
  }
  .head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin-bottom: 6px;
  }
  .seg {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  label {
    position: relative;
    cursor: pointer;
    font-size: var(--t-sm);
    border: 1px solid var(--rule);
    background: var(--raised);
    border-radius: 999px;
    padding: 6px 12px;
    color: var(--ink-2);
    line-height: 1.3;
  }
  label:hover {
    color: var(--ink);
  }
  label.on {
    color: var(--on-accent);
    background: var(--accent);
    border-color: var(--accent);
    font-weight: 600;
  }
  input {
    position: absolute;
    opacity: 0;
    inset: 0;
    margin: 0;
    cursor: pointer;
  }
  label:has(input:focus-visible) {
    outline: 2px solid var(--accent);
    outline-offset: 2px;
  }
</style>
