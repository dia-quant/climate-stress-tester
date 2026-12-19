<script lang="ts">
  import { revealBars } from "../lib/reveal";
  let { parts }: { parts: { label: string; share: number; color: string }[] } = $props();
</script>

<div class="segbar" use:revealBars role="img" aria-label={parts.map((p) => `${p.label} ${Math.round(p.share * 100)}%`).join(", ")}>
  {#each parts.filter((p) => p.share > 0) as p (p.label)}
    <div data-grow title="{p.label} {Math.round(p.share * 100)}%" style="flex:{Math.max(p.share, 0.004)};background:{p.color}"></div>
  {/each}
</div>

<style>
  .segbar {
    display: flex;
    height: 22px;
    gap: 2px;
    margin: 0;
  }
  .segbar div {
    transform-origin: left center;
  }
  .segbar div:first-child {
    border-radius: 6px 0 0 6px;
  }
  .segbar div:last-child {
    border-radius: 0 6px 6px 0;
  }
</style>
