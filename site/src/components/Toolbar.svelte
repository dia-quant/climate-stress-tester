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

  <div class="group" role="group" aria-labelledby="tb-defences">
    <h2 id="tb-defences">Flood Defences</h2>
    <Select
      label="Default Flood Defences"
      bind:value={u.protection}
      options={entries(meta?.protectionModes)}
      help="Applies where the portfolio gives no flood_protection_rp."
    />
    <Toggle
      label="Defences Keep Their Height as Floods Worsen"
      bind:checked={u.dynamic}
      help="On: a defence built for today's 100-year flood protects against a less rare event in a wetter future. Off: it keeps its return period (understates climate change)."
    />
  </div>

  <div class="group" role="group" aria-labelledby="tb-credit">
    <h2 id="tb-credit">Credit Assumptions</h2>
    <p class="hint">Used where the portfolio has no loan or earnings columns. Illustrative defaults.</p>
    <details>
      <summary>Loan Terms and Plant Economics</summary>
      <div class="stack">
        <Slider label="LTV Cap" bind:value={u.ltv} min={0.3} max={0.8} step={0.05} format={(v) => v.toFixed(2)} />
        <Slider
          label="Debt Sizing DSCR"
          bind:value={u.sizing}
          min={1.2}
          max={2}
          step={0.05}
          format={(v) => `${v.toFixed(2)}×`}
          help="Loans are sized to the lower of the LTV cap and what this DSCR supports."
        />
        <Slider
          label="Loan Tenor (Years)"
          bind:value={u.tenor}
          min={5}
          max={30}
          help="Loans start today and amortise with level payments, so a 20-year loan is repaid by 2045."
        />
        <Slider label="Interest Rate (%)" bind:value={u.rate} min={4} max={15} step={0.5} format={(v) => v.toFixed(1)} />
        <Slider
          label="Power Tariff (per MWh)"
          bind:value={u.tariff}
          min={10}
          max={300}
          step={5}
          help="In the portfolio currency. Applies to power plants."
        />
        <Slider label="Insured Share of Physical Damage (%)" bind:value={u.insured} min={0} max={100} step={5} />
        <Slider
          label="Remaining Asset Life (Years)"
          bind:value={u.life}
          min={5}
          max={40}
          help="Horizon over which annual climate costs are capitalised into the collateral haircut."
        />
        <Slider label="Discount Rate (%)" bind:value={u.discount} min={3} max={15} step={0.5} format={(v) => v.toFixed(1)} />
      </div>
    </details>
    <Select
      label="Loan Book Over Time"
      bind:value={u.loanBook}
      options={entries(meta?.loanBooks)}
      help="Run-off: today's loans amortise and are gone at maturity (what this book will lose). Constant: the loans are refinanced at maturity instead of repaid, so each stays at its full amount to 2080 until it defaults (what staying lent to these plants costs as the climate changes)."
    />
    <Select
      label="Transition Scenario"
      bind:value={u.transition}
      options={entries(meta?.transitions)}
      help="NGFS Phase 5 (Nov 2024) carbon price path applied to plant emissions: the country's own path where NGFS reports it (India), the world path otherwise."
    />
    <Select
      label="NGFS Model"
      bind:value={u.carbonModel}
      options={entries(meta?.carbonModels)}
      help="The three NGFS models give different carbon prices and fossil generation for the same scenario. Prices and generation always come from the same model. The median picks, for each scenario, the model whose run gives the median lifetime loss for this portfolio."
    />
    <Slider
      label="Pass-Through Under Long-Term Contracts (%)"
      bind:value={u.passContract}
      min={0}
      max={100}
      step={5}
      format={pc}
      help="Share of carbon cost recovered from buyers on contracted sales, e.g. under change-in-law clauses in power purchase agreements. Recovery is often partial and late. Results are very sensitive to it."
    />
    <Slider
      label="Pass-Through on Open-Market Sales (%)"
      bind:value={u.passMarket}
      min={0}
      max={100}
      step={5}
      format={pc}
      help="Share recovered on power sold in short-term markets, through higher exchange prices when fossil plants set the price."
    />
    <Slider
      label="Share Sold Under Long-Term Contracts (%)"
      bind:value={u.contracted}
      min={0}
      max={100}
      format={pc}
      help="Default 87%: short-term transactions were 13% of India's generation in 2024-25 (CERC, Report on Short-term Power Market in India 2024-25, Table 9)."
    />
    <Select
      label="Fossil Plant Output"
      bind:value={u.outputResponse}
      options={entries(meta?.outputResponses)}
      help="How plants share their fuel's falling generation in the NGFS scenario. Oldest first: plants close in order of commissioning year and the rest keep today's output. Equally: every plant runs less by the same share. Unchanged: plants keep today's output and pay carbon on it. In every case a plant that cannot cover its fixed costs retires."
    />
    <Toggle
      label="Include Flagged Assets in Credit Totals"
      bind:checked={u.includeFlagged}
      help="Assets flagged for review carry implausibly high losses; by default they are reported separately rather than mixed into portfolio credit metrics."
    />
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
  .stack {
    display: grid;
    gap: 14px;
    padding: 4px 12px 14px;
  }
</style>
