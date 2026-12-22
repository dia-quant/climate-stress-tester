<script lang="ts">
  import type { Snippet } from "svelte";
  import { app } from "../lib/state.svelte";
  import Icon, { type IconName } from "./Icon.svelte";
  import LazyMaths from "./LazyMaths.svelte";
  let {
    title,
    aside = "",
    icon = "bars",
    id = "",
    maths = [],
    children,
  }: { title: string; aside?: string; icon?: IconName; id?: string; maths?: string[]; children: Snippet } = $props();
  const headingId = `p-${Math.random().toString(36).slice(2, 9)}`;
</script>

<section class="panel" aria-labelledby={headingId} {id}>
  <header>
    <span class="badge"><Icon name={icon} /></span>
    <h2 id={headingId}>{title}</h2>
    {#if aside}<p class="aside">{aside}</p>{/if}
  </header>
  <div class="body">
    {@render children()}
    {#if app.ui.nerd && maths.length}<LazyMaths ids={maths} />{/if}
  </div>
</section>

<style>
  .panel {
    container-type: inline-size;
    background: var(--panel);
    border: 1px solid var(--rule);
    border-radius: var(--r-panel);
    padding: 16px 20px 20px;
    min-width: 0;
  }
  header {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    column-gap: 12px;
    row-gap: 2px;
    margin-bottom: 16px;
  }
  .badge {
    width: 36px;
    height: 36px;
    border-radius: 50%;
    display: grid;
    place-items: center;
    background: var(--raised);
    border: 1px solid var(--rule);
    color: var(--ink-2);
    flex: none;
  }
  h2 {
    font-size: var(--t-md);
    font-weight: 600;
  }
  /* One vertical rhythm for everything in a panel: tiles, legends, charts, tables and notes. */
  .body {
    display: flex;
    flex-direction: column;
    gap: 14px;
    min-width: 0;
  }
  .body > :global(*) {
    margin-top: 0;
    margin-bottom: 0;
  }
  /* "Title | aside", as in the reference: a hairline divider, then quieter text */
  .aside {
    margin: 0;
    font-size: var(--t-sm);
    color: var(--ink-2);
    padding-left: 12px;
    border-left: 1px solid var(--rule);
    line-height: 1.2;
  }
  /* A narrow panel puts the side note on its own line, under the title. */
  @container (max-width: 680px) {
    .aside {
      flex-basis: 100%;
      padding-left: 48px;
      border-left: none;
      margin-top: -4px;
    }
  }
  @media (max-width: 640px) {
    .panel {
      padding: 14px 14px 16px;
      border-radius: 18px;
    }
  }
</style>
