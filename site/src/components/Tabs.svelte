<script lang="ts">
  import { TABS, type Tab } from "../lib/state.svelte";
  import Icon, { type IconName } from "./Icon.svelte";
  let { value = $bindable(), panelId }: { value: Tab; panelId: string } = $props();
  const ICONS: Record<Tab, IconName> = {
    Dashboard: "dashboard",
    Credit: "coin",
    Assets: "list",
    "Asset Detail": "pin",
    Heat: "thermo",
    "Review & Data Quality": "check",
    Method: "book",
  };
  let buttons: HTMLButtonElement[] = [];

  function key(e: KeyboardEvent, i: number) {
    const last = TABS.length - 1;
    const next = { ArrowRight: i === last ? 0 : i + 1, ArrowLeft: i === 0 ? last : i - 1, Home: 0, End: last }[e.key];
    if (next === undefined) return;
    e.preventDefault();
    value = TABS[next];
    buttons[next]?.focus();
  }
  // Keep the open tab in view when the bar scrolls sideways (phones).
  $effect(() => {
    const i = TABS.indexOf(value);
    buttons[i]?.scrollIntoView({ block: "nearest", inline: "nearest" });
  });
</script>

<div class="bar">
  <div role="tablist" aria-label="Dashboard sections">
    {#each TABS as t, i}
      <button
        bind:this={buttons[i]}
        role="tab"
        id="tab-{i}"
        aria-selected={value === t}
        aria-controls={panelId}
        tabindex={value === t ? 0 : -1}
        onclick={() => (value = t)}
        onkeydown={(e) => key(e, i)}
      >
        <Icon name={ICONS[t]} size={16} />
        <span>{t}</span>
      </button>
    {/each}
  </div>
</div>

<style>
  .bar {
    position: sticky;
    top: 10px;
    z-index: 5;
    display: flex;
    justify-content: center;
    margin: 6px 0 18px;
  }
  [role="tablist"] {
    display: flex;
    gap: 2px;
    padding: 4px;
    max-width: 100%;
    overflow-x: auto;
    scrollbar-width: none;
    background: color-mix(in srgb, var(--panel) 88%, transparent);
    backdrop-filter: blur(10px);
    border: 1px solid var(--rule);
    border-radius: 999px;
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
  }
  [role="tablist"]::-webkit-scrollbar {
    display: none;
  }
  button {
    flex: none;
    display: flex;
    align-items: center;
    gap: 7px;
    background: none;
    border: none;
    border-radius: 999px;
    padding: 8px 14px;
    font-size: var(--t-sm);
    font-weight: 500;
    color: var(--ink-2);
    cursor: pointer;
    white-space: nowrap;
  }
  button:hover {
    color: var(--ink);
  }
  button[aria-selected="true"] {
    color: var(--on-accent);
    background: var(--accent);
    font-weight: 600;
  }
  button:focus-visible {
    outline-offset: -2px;
  }
  /* A narrow dashboard pane: labels only, tighter, so all seven sections fit without scrolling. */
  @container dash (max-width: 760px) {
    button :global(svg) {
      display: none;
    }
    button {
      padding: 8px 10px;
      font-size: 13px;
    }
  }
  @container dash (max-width: 560px) {
    .bar {
      justify-content: flex-start;
    }
  }
</style>
