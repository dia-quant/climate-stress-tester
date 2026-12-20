<script lang="ts">
  // An assumption's explanation: what it is, why someone would change it, what changing it reflects, and how far
  // it moves lifetime credit loss with everything else as currently set (worked out when first opened).
  import { ASSUMPTIONS } from "../lib/glossary";
  import { impactOf, type Impact, type Sweep } from "../lib/impact";
  import { SCENARIO_NAMES } from "../lib/results";
  import Tip from "./Tip.svelte";

  let { k, name, zone, sweep }: { k: string; name: string; zone?: HTMLElement; sweep?: Sweep } = $props();
  const info = $derived(ASSUMPTIONS[k]);
  let impact = $state<Impact | null | "busy">(null);

  async function measure() {
    if (!sweep) return;
    impact = "busy";
    impact = await impactOf(sweep.key, sweep.values, sweep.label).catch(() => null);
  }
  const fmt = (v: number) => Math.round(v).toLocaleString("en-US");
</script>

{#if info}
  <Tip kind="info" label="About {name}" side="right" {zone} onopen={measure}>
    {#snippet content()}
      <span class="name">{name}</span>
      <span class="sec"><span class="h">What it is</span>{info.what}</span>
      <span class="sec"><span class="h">Why change it</span>{info.why}</span>
      <span class="sec"><span class="h">What changing it reflects</span>{info.reflects}</span>
      {#if sweep}
        <span class="sec impact" aria-live="polite">
          <span class="h">Effect on lifetime credit loss</span>
          {#if impact === "busy"}
            Working it out…
          {:else if impact}
            {#if Math.round(impact.hi) - Math.round(impact.lo) < 1}
              No visible effect with the other settings as they are ({fmt(impact.now)} bps, {SCENARIO_NAMES[impact.scenario]}).
            {:else}
              From <strong class="num">{fmt(impact.lo)}</strong> bps ({impact.loAt}) to
              <strong class="num">{fmt(impact.hi)}</strong> bps ({impact.hiAt}); now {fmt(impact.now)} bps.
              {SCENARIO_NAMES[impact.scenario]}, everything else as set.
            {/if}
          {:else}
            Not available for this setting.
          {/if}
        </span>
      {/if}
    {/snippet}
  </Tip>
{/if}

<style>
  .name {
    display: block;
    font-family: var(--display);
    font-weight: 600;
    font-size: var(--t-sm);
    margin-bottom: 8px;
  }
  .sec {
    display: block;
    margin-top: 7px;
    color: var(--ink);
  }
  .h {
    display: block;
    font-size: 10.5px;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--accent);
    margin-bottom: 1px;
  }
  .impact {
    margin-top: 10px;
    padding-top: 9px;
    border-top: 1px solid var(--rule);
  }
  .impact strong {
    font-weight: 600;
  }
</style>
