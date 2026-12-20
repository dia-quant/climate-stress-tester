<script lang="ts">
  import { app, PORTFOLIOS } from "../lib/state.svelte";
  import Segmented from "./Segmented.svelte";
  import Select from "./Select.svelte";
  import Slider from "./Slider.svelte";
  import Toggle from "./Toggle.svelte";

  let { onAbout }: { onAbout: () => void } = $props();
  const u = app.ui;
  const meta = $derived(app.meta);
  const entries = (o: Record<string, string> | undefined) => Object.entries(o ?? {}) as [string, string][];
  const pc = (v: number) => `${v}%`;
  const LAB = "https://climate-stress-tester.streamlit.app/";
</script>

<div class="toolbar">
  <div class="brand">
    <svg width="28" height="28" viewBox="0 0 34 34" aria-hidden="true"
      ><g fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round"
        ><path d="M17 3v6M17 25v6M3 17h6M25 17h6M7.1 7.1l4.2 4.2M22.7 22.7l4.2 4.2M7.1 26.9l4.2-4.2M22.7 11.3l4.2-4.2" /></g
      ><circle cx="17" cy="17" r="4.2" fill="currentColor" /></svg
    >
    <span>Climate Stress Tester</span>
  </div>
  <button type="button" class="about" onclick={onAbout}>About this tool</button>

  <div class="group" role="group" aria-labelledby="tb-portfolio">
    <h2 id="tb-portfolio">Portfolio</h2>
    <Segmented label="Portfolio" hideLabel bind:value={u.portfolio} options={PORTFOLIOS.map((p) => [p.slug, p.name])} />
    <p class="hint">
      To stress-test your own CSV, or try adaptation measures such as raising plants or upgrading defences, use the
      <a href={LAB} target="_blank" rel="noopener">live lab</a>.
    </p>
  </div>

  <div class="group" role="group" aria-labelledby="tb-main">
    <h2 id="tb-main">Assumptions</h2>
    <p class="hint">
      Most influential first: ordered by how far each can move lifetime credit loss. Hover or tap a name for what it
      means, why you might change it and what that would reflect. Loan and plant figures are illustrative, used where
      the portfolio has none.
    </p>
    <Select label="Transition Scenario" bind:value={u.transition} options={entries(meta?.transitions)} explain="transition" sweep="transition" />
    <Slider label="Power Tariff (per MWh)" bind:value={u.tariff} min={10} max={300} step={5} explain="tariff" sweep="tariff" />
    <Select label="Default Flood Defences" bind:value={u.protection} options={entries(meta?.protectionModes)} explain="protection" sweep="protection" />
    <Select label="NGFS Model" bind:value={u.carbonModel} options={entries(meta?.carbonModels)} explain="carbonModel" sweep="carbonModel" />
    <Slider label="Debt Sizing DSCR" bind:value={u.sizing} min={1.2} max={2} step={0.05} format={(v) => `${v.toFixed(2)}×`} explain="sizing" sweep="sizing" />
    <Slider label="LTV Cap" bind:value={u.ltv} min={0.3} max={0.8} step={0.05} format={(v) => v.toFixed(2)} explain="ltv" sweep="ltv" />
    <Slider
      label="Pass-Through Under Long-Term Contracts (%)"
      bind:value={u.passContract}
      min={0}
      max={100}
      step={5}
      format={pc}
      explain="passContract"
      sweep="passContract"
    />
    <Slider label="Insured Share of Physical Damage (%)" bind:value={u.insured} min={0} max={100} step={5} format={pc} explain="insured" sweep="insured" />
    <Slider label="Loan Tenor (Years)" bind:value={u.tenor} min={5} max={30} explain="tenor" sweep="tenor" />
    <Select label="Loan Book Over Time" bind:value={u.loanBook} options={entries(meta?.loanBooks)} explain="loanBook" sweep="loanBook" />

    <details>
      <summary>Smaller Effects <span class="count">7</span></summary>
      <div class="stack">
        <Slider label="Discount Rate (%)" bind:value={u.discount} min={3} max={15} step={0.5} format={(v) => v.toFixed(1)} explain="discount" sweep="discount" />
        <Slider
          label="Share Sold Under Long-Term Contracts (%)"
          bind:value={u.contracted}
          min={0}
          max={100}
          format={pc}
          explain="contracted"
          sweep="contracted"
        />
        <Slider label="Remaining Asset Life (Years)" bind:value={u.life} min={5} max={40} explain="life" sweep="life" />
        <Slider label="Interest Rate (%)" bind:value={u.rate} min={4} max={15} step={0.5} format={(v) => v.toFixed(1)} explain="rate" sweep="rate" />
        <Select label="Fossil Plant Output" bind:value={u.outputResponse} options={entries(meta?.outputResponses)} explain="outputResponse" sweep="outputResponse" />
        <Slider
          label="Pass-Through on Open-Market Sales (%)"
          bind:value={u.passMarket}
          min={0}
          max={100}
          step={5}
          format={pc}
          explain="passMarket"
          sweep="passMarket"
        />
        <Toggle label="Defences Keep Their Height as Floods Worsen" bind:checked={u.dynamic} explain="dynamic" sweep="dynamic" />
      </div>
    </details>
  </div>

  <div class="group" role="group" aria-labelledby="tb-report">
    <h2 id="tb-report">Reporting</h2>
    <Toggle label="Include Flagged Assets in Credit Totals" bind:checked={u.includeFlagged} explain="includeFlagged" />
  </div>
</div>

<style>
  .toolbar {
    display: grid;
    gap: 22px;
    padding: 20px 18px 40px;
  }
  .brand {
    display: flex;
    align-items: center;
    gap: 10px;
    font-family: var(--display);
    font-weight: 600;
    font-size: var(--t-md);
  }
  .about {
    background: var(--raised);
    border: 1px solid var(--rule);
    border-radius: var(--r-control);
    padding: 9px 12px;
    cursor: pointer;
    font-size: var(--t-sm);
    text-align: left;
  }
  .about:hover {
    border-color: var(--accent);
  }
  .group {
    display: grid;
    gap: 14px;
  }
  h2 {
    font-size: var(--t-md);
    padding-bottom: 8px;
    border-bottom: 1px solid var(--rule);
  }
  .hint {
    margin: 0;
    font-size: var(--t-xs);
    color: var(--ink-2);
    line-height: 1.5;
  }
  details {
    border: 1px solid var(--rule);
    border-radius: var(--r-control);
  }
  summary {
    cursor: pointer;
    padding: 9px 12px;
    font-size: var(--t-sm);
  }
  .count {
    margin-left: 4px;
    padding: 1px 7px;
    border-radius: 999px;
    background: var(--raised);
    color: var(--ink-2);
    font-size: var(--t-xs);
  }
  .stack {
    display: grid;
    gap: 14px;
    padding: 4px 12px 14px;
  }
</style>
