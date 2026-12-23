<script lang="ts">
  import Globe from "./components/Globe.svelte";
  import Icon from "./components/Icon.svelte";
  import Intro from "./components/Intro.svelte";
  import LazyMaths from "./components/LazyMaths.svelte";
  import Segmented from "./components/Segmented.svelte";
  import Select from "./components/Select.svelte";
  import Tabs from "./components/Tabs.svelte";
  import TargetCursor from "./components/TargetCursor.svelte";
  import Term from "./components/Term.svelte";
  import Toolbar from "./components/Toolbar.svelte";
  import { money } from "./lib/format";
  import { creditLayer, heatLayer, holdingsPayload, lossLayers, reviewLayer } from "./lib/globe/build";
  import { lattice } from "./lib/globe/layers";
  import { METRIC_TITLES, SCENARIO_NAMES, TOTAL } from "./lib/results";
  import { pauseSmoothScroll, scrollToEl, startSmoothScroll } from "./lib/smooth";
  import { app } from "./lib/state.svelte";
  import AssetDetail from "./tabs/AssetDetail.svelte";
  import Assets from "./tabs/Assets.svelte";
  import Credit from "./tabs/Credit.svelte";
  import Dashboard from "./tabs/Dashboard.svelte";
  import Heat from "./tabs/Heat.svelte";
  import Method from "./tabs/Method.svelte";
  import Review from "./tabs/Review.svelte";

  const u = app.ui;
  const DESKTOP = "(min-width: 1100px)";
  let desktop = $state(matchMedia(DESKTOP).matches);
  let drawer = $state<HTMLDialogElement>();
  let drawerOpen = $state(false);
  let toolbarHidden = $state(false);
  let introOpen = $state(
    new URLSearchParams(location.search).get("intro") !== "off" && sessionStorage.getItem("intro-seen") !== "1",
  );
  let dash = $state<HTMLElement>();
  let globeMaths = $state(false);

  $effect(() => {
    const mq = matchMedia(DESKTOP);
    const on = () => (desktop = mq.matches);
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  });
  // Remember the summary only once it has actually been shown and closed (not for ?intro=off links).
  let introShown = false;
  $effect(() => {
    if (introOpen) introShown = true;
    else if (introShown) sessionStorage.setItem("intro-seen", "1");
  });
  $effect(() => {
    if (!drawer) return;
    if (drawerOpen && !drawer.open) drawer.showModal();
    if (!drawerOpen && drawer.open) drawer.close();
  });
  $effect(() => {
    if (desktop) drawerOpen = false;
  });
  // Smooth scrolling on desktop; the page stays put while a dialog is open.
  $effect(() => (desktop ? startSmoothScroll() : undefined));
  $effect(() => pauseSmoothScroll(introOpen || drawerOpen));

  // Data: reload when the portfolio or the defence variant changes.
  $effect(() => {
    void u.portfolio;
    void app.variantName;
    app.load();
  });
  // Shareable URL for the current view.
  $effect(() => {
    void [u.portfolio, u.tab, u.scenario, u.horizon, u.metric, u.nerd];
    app.syncUrl();
  });
  // A new tab starts at its top (smoothly, unless reduced motion is set).
  let lastTab = u.tab;
  $effect(() => {
    if (u.tab === lastTab) return;
    lastTab = u.tab;
    if (dash && dash.getBoundingClientRect().top < 0) scrollToEl(dash);
  });

  const r = $derived(app.results);
  const meta = $derived(app.meta);
  const unit = $derived(app.base?.currency ?? "");
  const lat = $derived(meta ? lattice(meta.globe.n, meta.globe.land) : null);
  const topIds = $derived.by(() => {
    if (!r) return [];
    const b = r.assets(TOTAL, u.metric, u.scenario, u.horizon);
    return r.ids
      .map((id, i) => [id, b[i].central] as const)
      .sort((x, y) => y[1] - x[1])
      .slice(0, 15)
      .map(([id]) => id);
  });
  // Each tab's globe layer recomputes only when its own inputs change.
  const lossL = $derived(r && lat ? lossLayers(r, lat, unit, u.metric, u.scenario, u.horizon, u.assetId ?? topIds[0] ?? null, topIds) : null);
  const creditL = $derived(
    r && lat && app.credit && meta
      ? creditLayer(r, lat, app.credit.loans, u.scenario, meta.transitions[u.transition], app.excluded)
      : null,
  );
  const heatL = $derived(r && lat && app.base ? heatLayer(r, lat, app.base, u.scenario) : null);
  const reviewL = $derived(r && lat && app.variant ? reviewLayer(r, lat, app.variant) : null);
  const layers = $derived.by(() => {
    if (!lossL) return null;
    const out: Record<string, NonNullable<typeof creditL>> = { ...lossL };
    if (creditL) out.Credit = creditL;
    if (heatL) out.Heat = heatL;
    if (reviewL) out["Review & Data Quality"] = reviewL;
    return out;
  });
  const holdings = $derived(r ? holdingsPayload(r) : null);

  const scenarioOptions = $derived(
    (["ssp585", "ssp245"] as const).map((s) => [s, `${SCENARIO_NAMES[s]} (${meta?.scenarios[s].warming ?? ""} by 2100)`]) as [
      string,
      string,
    ][],
  );
</script>

<a class="skip-link" href="#dashboard">Skip to the dashboard</a>

<div class="shell" class:hide-tools={toolbarHidden}>
  {#if desktop}
    <aside class="tools" aria-label="Portfolio and assumptions" hidden={toolbarHidden} data-lenis-prevent>
      <Toolbar onAbout={() => (introOpen = true)} />
    </aside>
  {:else}
    <header class="topbar">
      <span class="brand">Climate Stress Tester</span>
      <div class="actions">
        <button type="button" onclick={() => (introOpen = true)}>About</button>
        <button type="button" class="primary" onclick={() => (drawerOpen = true)} aria-haspopup="dialog">
          <Icon name="sliders" size={16} /> Assumptions
        </button>
      </div>
    </header>
  {/if}

  <div class="globe-pane" role="region" aria-label="Globe of holdings and loss intensity">
    <div class="globe-card">
      {#if desktop}
        <button
          type="button"
          class="tools-toggle"
          onclick={() => (toolbarHidden = !toolbarHidden)}
          aria-expanded={!toolbarHidden}
          ><Icon name="sliders" size={15} /><span>{toolbarHidden ? "Show assumptions" : "Hide assumptions"}</span></button
        >
      {/if}
      {#if u.nerd}
        <button type="button" class="globe-maths-btn" aria-expanded={globeMaths} onclick={() => (globeMaths = !globeMaths)}
          ><span aria-hidden="true">Σ</span> {globeMaths ? "Hide" : "Globe"} maths</button
        >
        {#if globeMaths}
          <div class="globe-maths" data-lenis-prevent><LazyMaths ids={["globe"]} fixed /></div>
        {/if}
      {/if}
      {#if meta && holdings && layers}
        <Globe n={meta.globe.n} land={meta.globe.land} {holdings} {layers} tab={u.tab} />
      {:else}
        <div class="globe-wait" aria-hidden="true"></div>
      {/if}
    </div>
  </div>

  <main id="dashboard" class="dash" bind:this={dash} tabindex="-1">
    {#if app.error}
      <div class="status error" role="alert">
        <p>{app.error}</p>
        <button type="button" onclick={() => app.load()}>Try again</button>
      </div>
    {:else if !r || !meta}
      <div class="status" role="status">Loading the portfolio…</div>
    {:else}
      <section class="hero" aria-label="Portfolio and scenario">
        <div class="id">
          <span class="badge"><Icon name="globe" size={20} /></span>
          <div>
            <h1>{app.base?.name}</h1>
            <p>
              <span>{r.ids.length} holdings</span><span class="sep" aria-hidden="true"></span><span
                >{money(r.totalValue, unit)}</span
              ><span class="sep" aria-hidden="true"></span><span>Climate risk, {SCENARIO_NAMES[u.scenario]} {u.horizon}</span>
            </p>
          </div>
        </div>
        <label class="nerd-switch">
          <input type="checkbox" role="switch" bind:checked={u.nerd} />
          <span class="track" aria-hidden="true"></span>
          <span><span class="sig" aria-hidden="true">Σ</span> Nerd Mode</span>
        </label>
        <div class="filters">
          <Select label="Scenario" bind:value={u.scenario} options={scenarioOptions} explain="scenario" />
          <Select label="Horizon" bind:value={u.horizon} options={[...meta.horizons].reverse().map((h): [string, string] => [h, h])} explain="horizon" />
          <Segmented label="Loss Metric" bind:value={u.metric} options={Object.entries(METRIC_TITLES) as [string, string][]} explain="metric" />
        </div>
        <p class="scen-note">
          <Term k={u.scenario} /> reaches {meta.scenarios[u.scenario].warming} by 2100 (IPCC AR6 best estimate): {meta
            .scenarios[u.scenario].ngfs}.
        </p>
      </section>

      <Tabs bind:value={u.tab} panelId="tabpanel" />

      <div id="tabpanel" role="tabpanel" aria-labelledby="tab-{['Dashboard', 'Credit', 'Assets', 'Asset Detail', 'Heat', 'Review & Data Quality', 'Method'].indexOf(u.tab)}" class:busy={app.loading}>
        {#if u.tab === "Dashboard"}
          <Dashboard />
        {:else if u.tab === "Credit"}
          <Credit />
        {:else if u.tab === "Assets"}
          <Assets />
        {:else if u.tab === "Asset Detail"}
          <AssetDetail />
        {:else if u.tab === "Heat"}
          <Heat />
        {:else if u.tab === "Review & Data Quality"}
          <Review />
        {:else}
          <Method />
        {/if}
      </div>

      <footer class="colophon">
        <div><h2>Portfolio</h2><p>{app.base?.name}, {r.ids.length} assets, {money(r.totalValue, unit)}</p></div>
        <div><h2>Coverage</h2><p>{app.base?.coverage}</p></div>
        <div>
          <h2>Data Sources</h2>
          <p>
            WRI Aqueduct Floods, FLOPROS, JRC damage curves, IRIS cyclones, OS-Climate heat and drought, NGFS Phase 5,
            WRI power plant database, Moody's default and recovery rates, CERC.
          </p>
        </div>
        <div>
          <h2>Basis</h2>
          <p>
            {meta.protectionModes[u.protection]}; defence {u.dynamic ? "heights" : "return periods"} held fixed;
            screening-grade, ~1 km flood resolution.
          </p>
        </div>
      </footer>
    {/if}
  </main>
</div>

{#if !desktop}
  <dialog class="drawer" bind:this={drawer} aria-label="Portfolio and assumptions" onclose={() => (drawerOpen = false)} data-lenis-prevent>
    <div class="drawer-head">
      <span>Assumptions</span>
      <button type="button" onclick={() => (drawerOpen = false)}>Done</button>
    </div>
    <Toolbar
      onAbout={() => {
        drawerOpen = false;
        introOpen = true;
      }}
    />
  </dialog>
{/if}

<Intro bind:open={introOpen} />

{#if desktop && !introOpen}<TargetCursor region={dash} />{/if}

<style>
  .shell {
    display: grid;
    grid-template-columns: var(--toolbar) minmax(0, 44fr) minmax(0, 56fr);
    min-height: 100vh;
  }
  /* Without the toolbar the page has two columns, so the globe keeps its own column. */
  .shell.hide-tools {
    grid-template-columns: minmax(0, 44fr) minmax(0, 56fr);
  }
  .tools {
    position: sticky;
    top: 0;
    height: 100vh;
    overflow-y: auto;
    border-right: 1px solid var(--rule);
    background: #101318;
    scrollbar-width: thin;
  }
  .tools[hidden] {
    display: none;
  }

  .globe-pane {
    position: sticky;
    top: 0;
    height: 100vh;
    padding: 16px 8px 16px 16px;
  }
  .globe-card {
    position: relative;
    height: 100%;
    border-radius: var(--r-panel);
    border: 1px solid var(--rule);
    background: radial-gradient(120% 80% at 50% 55%, #141a24 0%, var(--panel) 55%, #111419 100%);
    overflow: hidden;
    --globe-h: 100%;
  }
  .globe-wait {
    position: absolute;
    inset: 0;
  }
  .tools-toggle {
    position: absolute;
    left: 16px;
    top: 16px;
    z-index: 3;
    display: none;
    align-items: center;
    gap: 7px;
    background: var(--raised);
    border: 1px solid var(--rule);
    border-radius: 999px;
    padding: 6px 12px 6px 10px;
    font-size: var(--t-xs);
    cursor: pointer;
    color: var(--ink-2);
  }
  /* Shown while the toolbar is hidden (to bring it back), and on hover or focus of the globe card */
  .hide-tools .tools-toggle,
  .globe-card:hover .tools-toggle,
  .tools-toggle:focus-visible {
    display: inline-flex;
  }
  .tools-toggle:hover {
    color: var(--ink);
  }

  .dash {
    padding: 16px 24px 48px 16px;
    min-width: 0;
    outline: none;
    container: dash / inline-size;
  }
  .status {
    padding: 60px 0;
    color: var(--ink-2);
  }
  .status.error {
    color: var(--critical);
  }

  .hero {
    background: var(--panel);
    border: 1px solid var(--rule);
    border-radius: var(--r-panel);
    padding: 16px 20px;
    display: grid;
    gap: 14px;
  }
  /* Nerd mode switch: top right of the hero card (below the title on narrow screens). */
  .hero {
    position: relative;
    container-type: inline-size;
  }
  .hero .id {
    padding-right: 150px; /* room for the switch */
  }
  .nerd-switch {
    position: absolute;
    top: 18px;
    right: 20px;
    display: flex;
    align-items: center;
    gap: 9px;
    font-size: var(--t-sm);
    cursor: pointer;
  }
  .nerd-switch input {
    position: absolute;
    opacity: 0;
    width: 1px;
    height: 1px;
  }
  .nerd-switch .track {
    width: 34px;
    height: 20px;
    border-radius: 10px;
    background: var(--rule);
    position: relative;
    transition: background 150ms;
  }
  .nerd-switch .track::after {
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
  .nerd-switch input:checked + .track {
    background: var(--accent);
  }
  .nerd-switch input:checked + .track::after {
    transform: translateX(14px);
  }
  .nerd-switch input:focus-visible + .track {
    outline: 2px solid var(--accent);
    outline-offset: 2px;
  }
  .sig {
    font-family: Georgia, serif;
    color: var(--accent);
  }
  @container (max-width: 560px) {
    .nerd-switch {
      position: static;
      justify-self: start;
    }
    .hero .id {
      padding-right: 0;
    }
  }
  .globe-maths-btn {
    position: absolute;
    right: 16px;
    bottom: 16px;
    z-index: 4;
    background: var(--raised);
    color: var(--ink);
    border: 1px solid var(--rule);
    border-radius: 999px;
    padding: 6px 12px;
    font: inherit;
    font-size: var(--t-xs);
    cursor: pointer;
  }
  .globe-maths-btn:hover,
  .globe-maths-btn[aria-expanded="true"] {
    border-color: var(--accent);
  }
  .globe-maths {
    position: absolute;
    left: 12px;
    right: 12px;
    bottom: 56px;
    max-height: calc(100% - 80px);
    overflow: auto;
    z-index: 4;
    background: var(--panel);
    border-radius: var(--r-tile);
    box-shadow: 0 12px 40px rgb(0 0 0 / 0.5);
  }
  .id {
    display: flex;
    align-items: center;
    gap: 14px;
  }
  .badge {
    width: 44px;
    height: 44px;
    border-radius: 50%;
    display: grid;
    place-items: center;
    background: var(--raised);
    border: 1px solid var(--rule);
    color: var(--accent);
    flex: none;
  }
  h1 {
    font-size: var(--t-xl);
  }
  .id p {
    margin: 2px 0 0;
    color: var(--ink-2);
    font-size: var(--t-sm);
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 4px 0;
  }
  .sep {
    width: 1px;
    height: 12px;
    background: var(--rule);
    margin: 0 10px;
  }
  .filters {
    display: grid;
    grid-template-columns: minmax(0, 1.7fr) minmax(0, 1fr);
    gap: 14px;
    align-items: end;
  }
  .filters :global(fieldset) {
    grid-column: 1 / -1;
  }
  .scen-note {
    margin: 0;
    font-size: var(--t-xs);
    color: var(--ink-2);
  }

  #tabpanel {
    display: grid;
    grid-template-columns: minmax(0, 1fr); /* wide content (tables, code) scrolls inside, never widens the page */
    gap: var(--gap);
    transition: opacity 150ms;
  }
  #tabpanel.busy {
    opacity: 0.55;
  }

  .colophon {
    margin-top: 32px;
    padding-top: 16px;
    border-top: 1px solid var(--rule);
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 16px 28px;
  }
  .colophon h2 {
    font-size: var(--t-xs);
    font-weight: 600;
    color: var(--ink);
    margin-bottom: 4px;
  }
  .colophon p {
    margin: 0;
    font-size: var(--t-xs);
    color: var(--ink-2);
    line-height: 1.55;
  }

  /* ---------------- Below 1100px: top bar, globe on top, dashboard below, assumptions in a drawer */
  @media (max-width: 1099px) {
    .shell,
    .shell.hide-tools {
      display: block;
    }
    .topbar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      padding: 12px 14px;
    }
    .brand {
      font-weight: 700;
      font-size: var(--t-md);
    }
    .actions {
      display: flex;
      gap: 8px;
    }
    .actions button {
      display: flex;
      align-items: center;
      gap: 6px;
      background: var(--raised);
      border: 1px solid var(--rule);
      border-radius: 999px;
      padding: 7px 13px;
      font-size: var(--t-sm);
      cursor: pointer;
    }
    .actions button.primary {
      background: var(--accent);
      border-color: var(--accent);
      color: var(--on-accent);
      font-weight: 600;
    }
    .globe-pane {
      position: relative;
      height: max(320px, 46svh);
      padding: 0 12px;
    }
    .dash {
      padding: 14px 12px 40px;
    }
    .colophon {
      grid-template-columns: minmax(0, 1fr);
    }
  }

  .drawer {
    margin: 0 0 0 auto;
    height: 100dvh;
    max-height: 100dvh;
    width: min(380px, 92vw);
    padding: 0;
    border: none;
    border-left: 1px solid var(--rule);
    background: #101318;
    color: var(--ink);
  }
  .drawer::backdrop {
    background: rgba(5, 8, 13, 0.6);
  }
  .drawer-head {
    position: sticky;
    top: 0;
    z-index: 2;
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 12px 18px;
    background: #101318;
    border-bottom: 1px solid var(--rule);
    font-weight: 600;
  }
  .drawer-head button {
    background: var(--accent);
    color: var(--on-accent);
    border: none;
    border-radius: 999px;
    padding: 6px 14px;
    font-weight: 600;
    cursor: pointer;
  }
</style>
