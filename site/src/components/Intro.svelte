<script lang="ts">
  // The one-page summary: a native modal dialog (focus stays inside, Escape closes, focus returns after).
  let { open = $bindable() }: { open: boolean } = $props();
  let dialog: HTMLDialogElement;
  const REPO = "https://github.com/dia-quant/climate-stress-tester";

  $effect(() => {
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  });
</script>

<dialog bind:this={dialog} aria-labelledby="intro-title" onclose={() => (open = false)} data-lenis-prevent>
  <div class="sheet">
    <header>
      <h1 id="intro-title">Climate Portfolio Stress Tester</h1>
      <button type="button" class="close" onclick={() => (open = false)} aria-label="Close the summary">
        <svg viewBox="0 0 20 20" aria-hidden="true"><path d="M5 5l10 10M15 5 5 15" /></svg>
      </button>
    </header>
    <p class="lede">
      How much could climate change cost a portfolio of power plants and other physical assets, and what would that do to
      the loans secured on them? The tool turns open climate data into the numbers a credit analyst works with: expected
      loss, coverage ratios, climate-adjusted ratings and lifetime expected credit loss.
    </p>

    <ol class="steps">
      <li>
        <h2>Physical Risk</h2>
        <p>
          River and coastal floods, cyclone wind, and heat and drought downtime at each asset, from ~1 km open hazard maps
          for today and for SSP2-4.5 and SSP5-8.5 in 2030, 2050 and 2080. Damage curves and flood defences turn water depth
          and wind speed into money.
        </p>
        <p class="out"><b>Results:</b> expected annual loss, 1-in-100 and 1-in-250 year loss, days offline.</p>
      </li>
      <li>
        <h2>Transition Risk</h2>
        <p>
          NGFS Phase 5 carbon prices and fossil generation for India and the world. Fossil plants pay for the carbon they
          cannot pass on, run less as their fuel's generation falls (oldest plants first) and retire when they can no
          longer cover fixed costs.
        </p>
        <p class="out"><b>Results:</b> carbon cost, lost output, retirements.</p>
      </li>
      <li>
        <h2>Credit</h2>
        <p>
          Each plant backs one loan. Climate and transition costs come out of its cash flow, which sets its debt service
          coverage, a climate-adjusted rating and a default probability; lower collateral value raises loss given default.
          Loans amortise, and loss is followed year by year to repayment.
        </p>
        <p class="out"><b>Results:</b> lifetime expected loss, rating migration, covenant breaches.</p>
      </li>
    </ol>

    <div class="cols">
      <section>
        <h2>What the India Case Study Shows</h2>
        <ul>
          <li>
            <b>Flood risk is concentrated:</b> a handful of coastal and riverside plants carry most of the loss, so it is a
            name-concentration question for a lender.
          </li>
          <li>
            <b>Physical change arrives late:</b> it grows mostly after 2050, when today's 20-year loans are repaid. It matters
            more for new lending and asset values than for this book.
          </li>
          <li>
            <b>Transition drives credit loss:</b> its timing and how much carbon cost plants can pass on through their contracts
            decide most of the result.
          </li>
        </ul>
      </section>
      <section>
        <h2>Where to Start</h2>
        <ul>
          <li><b>Globe:</b> where the holdings are and where losses cluster; it follows the tab you open.</li>
          <li><b>Dashboard:</b> loss at a glance, by hazard and scenario.</li>
          <li><b>Credit:</b> lifetime expected loss, ratings and the transition sensitivity table.</li>
          <li><b>Asset Detail:</b> one plant traced from water depth to loan.</li>
          <li><b>Assumptions panel:</b> defences, loan terms, NGFS scenario, pass-through, loan book.</li>
        </ul>
      </section>
      <section>
        <h2>Built on Real Data</h2>
        <ul>
          <li>WRI Aqueduct Floods, FLOPROS defences, JRC damage curves, IRIS cyclones, OS-Climate heat and drought.</li>
          <li>NGFS Phase 5 scenarios (IIASA); WRI Global Power Plant Database.</li>
          <li>Moody's default and recovery rates; CERC power-market data for India.</li>
        </ul>
      </section>
      <section>
        <h2>Read With Care</h2>
        <ul>
          <li>
            <b>A screening tool, not an underwriting model.</b> Asset results are indicative; portfolio totals are more robust.
          </li>
          <li>
            Loan terms, margins, rating thresholds and pass-through rates are stated assumptions; replace them with real loan
            data.
          </li>
          <li>Rainfall flooding, correlated defaults and insurance are not modelled.</li>
        </ul>
      </section>
    </div>

    <footer>
      <p>
        Full method, sources and limitations: the Method tab and the <a href={REPO} target="_blank" rel="noopener"
          >project on GitHub</a
        >. Reopen this summary from "About this tool".
      </p>
      <button type="button" class="go" onclick={() => (open = false)}>Open the dashboard</button>
    </footer>
  </div>
</dialog>

<style>
  dialog {
    width: min(1080px, calc(100vw - 32px));
    max-height: calc(100dvh - 32px);
    padding: 0;
    border: 1px solid var(--rule);
    border-radius: 18px;
    background: var(--panel);
    color: var(--ink);
    overflow: auto;
  }
  dialog::backdrop {
    background: rgba(5, 8, 13, 0.72);
    backdrop-filter: blur(3px);
  }
  .sheet {
    padding: 28px 32px 26px;
  }
  header {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 16px;
  }
  h1 {
    font-size: var(--t-2xl);
  }
  .close {
    background: none;
    border: none;
    padding: 6px;
    cursor: pointer;
    color: var(--ink-2);
    border-radius: var(--r-control);
  }
  .close:hover {
    color: var(--ink);
    background: var(--raised);
  }
  .close svg {
    width: 20px;
    height: 20px;
    stroke: currentColor;
    stroke-width: 1.8;
    stroke-linecap: round;
  }
  .lede {
    font-size: var(--t-lg);
    line-height: 1.5;
    max-width: 70ch;
    margin: 12px 0 22px;
    color: var(--ink);
  }
  .steps {
    list-style: none;
    counter-reset: step;
    margin: 0 0 22px;
    padding: 0;
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 12px;
  }
  .steps li {
    counter-increment: step;
    background: var(--raised);
    border: 1px solid var(--rule);
    border-radius: var(--r-tile);
    padding: 16px;
  }
  .steps li::before {
    content: counter(step);
    font-family: var(--display);
    font-size: var(--t-xl);
    font-weight: 600;
    color: var(--accent);
  }
  .steps h2 {
    font-size: var(--t-md);
    margin: 6px 0;
  }
  .steps p {
    margin: 0;
    font-size: var(--t-sm);
    color: var(--ink-2);
  }
  .steps .out {
    margin-top: 10px;
    color: var(--ink);
  }
  .cols {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 18px 32px;
  }
  .cols h2 {
    font-size: var(--t-md);
    padding-bottom: 6px;
    margin-bottom: 8px;
    border-bottom: 1px solid var(--rule);
  }
  ul {
    margin: 0;
    padding-left: 18px;
    font-size: var(--t-sm);
  }
  li + li {
    margin-top: 4px;
  }
  footer {
    margin-top: 22px;
    padding-top: 14px;
    border-top: 1px solid var(--rule);
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 12px 24px;
  }
  footer p {
    margin: 0;
    font-size: var(--t-xs);
    color: var(--ink-2);
  }
  .go {
    background: var(--accent);
    color: var(--on-accent);
    border: none;
    border-radius: var(--r-control);
    padding: 10px 16px;
    font-weight: 600;
    cursor: pointer;
  }
  .go:hover {
    filter: brightness(1.08);
  }
  @media (max-width: 760px) {
    .sheet {
      padding: 20px 18px;
    }
    h1 {
      font-size: var(--t-xl);
    }
    .lede {
      font-size: var(--t-md);
    }
    .steps,
    .cols {
      grid-template-columns: minmax(0, 1fr);
    }
  }
</style>
