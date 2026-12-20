<script lang="ts">
  import { plain } from "../lib/rich";
  import Rich from "./Rich.svelte";
  export interface Kpi {
    label: string;
    icon: "loss" | "pct" | "range" | "pin" | "flag";
    value: string;
    note?: string | null;
  }
  let { rows }: { rows: Kpi[] } = $props();
  const ICONS: Record<Kpi["icon"], string> = {
    loss: '<rect x="2.5" y="6" width="19" height="12" rx="1.5"/><circle cx="12" cy="12" r="2.6"/><path d="M5.5 9v6M18.5 9v6"/>',
    pct: '<circle cx="7" cy="7" r="2.5"/><circle cx="17" cy="17" r="2.5"/><path d="M19 5 5 19"/>',
    range: '<path d="M4 12h16M4 8v8M20 8v8"/><circle cx="12" cy="12" r="2"/>',
    pin: '<path d="M12 21s-6.5-6.1-6.5-11a6.5 6.5 0 0 1 13 0c0 4.9-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.4"/>',
    flag: '<path d="M5 21V4M5 4h11l-2 4 2 4H5"/>',
  };
</script>

<dl class="kpis">
  {#each rows as r (plain(r.label))}
    <div class="kpi">
      <dt>
        <svg viewBox="0 0 24 24" aria-hidden="true">{@html ICONS[r.icon]}</svg>
        <span><Rich text={r.label} /></span>
      </dt>
      <dd>
        <span class="value num">{r.value}</span>
        {#if r.note}<span class="note"><Rich text={r.note} /></span>{/if}
      </dd>
    </div>
  {/each}
</dl>

<style>
  .kpis {
    margin: 0;
    display: grid;
    gap: 6px;
  }
  .kpi {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 1.2fr);
    align-items: center;
    gap: 14px;
    padding: 12px 0;
    border-bottom: 1px solid var(--line);
  }
  .kpi:last-child {
    border-bottom: none;
  }
  dt {
    display: flex;
    align-items: center;
    gap: 10px;
    font-family: var(--display);
    font-weight: 600;
    font-size: var(--t-sm);
    color: var(--ink-2);
  }
  svg {
    width: 24px;
    height: 24px;
    flex: none;
    stroke: var(--ink-2);
    fill: none;
    stroke-width: 1.5;
  }
  dd {
    margin: 0;
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    text-align: right;
    gap: 2px;
    min-width: 0;
  }
  .value {
    font-family: var(--display);
    font-size: var(--t-2xl);
    font-weight: 500;
    line-height: 1.1;
  }
  @media (max-width: 640px) {
    .value {
      font-size: var(--t-xl);
    }
  }
</style>
