<script lang="ts">
  import { buildChart, onReveal } from "../lib/reveal";
  // Renders an Observable Plot figure at the container's width, and again when the width changes.
  let { make, label, height = 300 }: { make: (width: number) => Element; label: string; height?: number } = $props();
  let box: HTMLDivElement;
  let width = $state(0);

  $effect(() => {
    const ro = new ResizeObserver(([e]) => (width = Math.floor(e.contentRect.width)));
    ro.observe(box);
    return () => ro.disconnect();
  });

  $effect(() => {
    if (!width) return;
    const el = make(width);
    // One accessible name for the whole chart (each has a table view or a ledger alongside); the plotting
    // library's labels on inner groups are not valid ARIA there.
    for (const n of el.querySelectorAll("[aria-label], [aria-description]")) {
      const mark = n.getAttribute("aria-label");
      if (mark) n.setAttribute("data-mark", mark); // keeps the mark type for the build-up animation
      n.removeAttribute("aria-label");
      n.removeAttribute("aria-description");
    }
    el.setAttribute("role", "img");
    el.setAttribute("aria-label", label);
    box.replaceChildren(el);
    // The first time the chart is seen, it draws itself; later renders (new data, resizing) just appear.
    if (!built) {
      built = true;
      cancel = onReveal(box, () => buildChart(box.firstElementChild ?? el));
    }
  });
  let built = false;
  let cancel = () => {};
  $effect(() => () => cancel());
</script>

<div class="chart" bind:this={box} style="min-height:{height}px"></div>

<style>
  .chart {
    width: 100%;
    overflow: hidden;
  }
  .chart :global(svg) {
    display: block;
    overflow: visible;
    font-family: var(--display);
  }
  .chart :global(figure) {
    margin: 0;
  }
  .chart :global([aria-label="tip"] path) {
    fill: var(--raised);
    stroke: var(--rule);
  }
</style>
