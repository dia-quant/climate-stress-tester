<script lang="ts">
  // An info button that shows a field's explanation in place (works with touch, keyboard and screen readers).
  let { text, id }: { text: string; id: string } = $props();
  let open = $state(false);
</script>

<button type="button" class="info" aria-expanded={open} aria-controls={id} onclick={() => (open = !open)}>
  <span class="visually-hidden">About this setting</span>
  <svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="8.2" /><path d="M10 9v5M10 6.2v.1" /></svg>
</button>
<p {id} class="help" hidden={!open}>{text}</p>

<style>
  .info {
    background: none;
    border: none;
    padding: 2px;
    cursor: pointer;
    color: var(--ink-2);
    line-height: 0;
    border-radius: 50%;
  }
  .info:hover,
  .info[aria-expanded="true"] {
    color: var(--ink);
  }
  svg {
    width: 17px;
    height: 17px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.5;
    stroke-linecap: round;
  }
  .help {
    grid-column: 1 / -1;
    margin: 4px 0 0;
    font-size: var(--t-xs);
    color: var(--ink-2);
    line-height: 1.5;
  }
</style>
