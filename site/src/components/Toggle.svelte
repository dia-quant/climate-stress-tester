<script lang="ts">
  import Help from "./Help.svelte";
  let { label, checked = $bindable(), help = "" }: { label: string; checked: boolean; help?: string } = $props();
  const id = `f-${Math.random().toString(36).slice(2, 9)}`;
</script>

<div class="field">
  <label for={id}>
    <input {id} type="checkbox" role="switch" bind:checked aria-describedby={help ? `${id}-help` : undefined} />
    <span class="track" aria-hidden="true"></span>
    <span>{label}</span>
  </label>
  {#if help}<Help text={help} id="{id}-help" />{/if}
</div>

<style>
  .field {
    display: grid;
    grid-template-columns: 1fr auto;
    align-items: start;
    gap: 4px 8px;
  }
  label {
    display: flex;
    align-items: flex-start;
    gap: 10px;
    font-size: var(--t-sm);
    cursor: pointer;
    line-height: 1.4;
  }
  input {
    position: absolute;
    opacity: 0;
    width: 1px;
    height: 1px;
  }
  .track {
    flex: none;
    width: 34px;
    height: 20px;
    margin-top: 1px;
    border-radius: 10px;
    background: var(--rule);
    position: relative;
    transition: background 150ms;
  }
  .track::after {
    content: "";
    position: absolute;
    top: 3px;
    left: 3px;
    width: 14px;
    height: 14px;
    border-radius: 50%;
    background: var(--ink);
    transition: transform 150ms;
  }
  input:checked + .track {
    background: var(--accent);
  }
  input:checked + .track::after {
    transform: translateX(14px);
  }
  input:focus-visible + .track {
    outline: 2px solid var(--accent);
    outline-offset: 2px;
  }
</style>
