"""The one-page summary shown when the site opens, and again from the sidebar's About button."""

from __future__ import annotations

import streamlit as st

REPO_URL = "https://github.com/dia-quant/climate-stress-tester"
INTRO_KEY = "intro_open"

CSS = """
<style>
div[role="dialog"]:has(.op) h2 { font-family: 'Space Grotesk', system-ui, sans-serif; font-weight: 700;
  font-size: 28px; letter-spacing: -.01em; }
.op { color: var(--ink); font-size: 13.5px; line-height: 1.55; }
.op .kicker { font-family: 'Space Grotesk', system-ui, sans-serif; font-weight: 600; font-size: 11.5px;
  letter-spacing: .16em; text-transform: uppercase; color: var(--ink2); }
.op .lede { font-size: 15.5px; line-height: 1.5; padding-bottom: 16px; margin-top: 6px;
  border-bottom: 1.5px solid var(--rule); margin-bottom: 18px; }
.op .steps { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 0; margin-bottom: 18px;
  border: 1.5px solid var(--rule); }
.op .step { padding: 14px 16px; }
.op .step + .step { border-left: 1px solid var(--rule); }
.op .step .n { font-family: 'Space Grotesk', system-ui, sans-serif; font-weight: 700; font-size: 22px; line-height: 1; }
.op .step h3, .op .col h3 { font-family: 'Space Grotesk', system-ui, sans-serif; font-weight: 600; font-size: 12px;
  letter-spacing: .14em; text-transform: uppercase; margin: 8px 0 6px 0; padding: 0; }
.op .step p { margin: 0; font-size: 13px; color: var(--ink2); }
.op .step .out { margin-top: 8px; font-size: 12.5px; color: var(--ink); }
.op .cols { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); column-gap: 28px; row-gap: 14px; }
.op .col h3 { border-bottom: 1px solid var(--rule); padding-bottom: 6px; margin: 0 0 8px 0; }
.op ul { margin: 0; padding-left: 18px; }
.op li { margin: 0 0 5px 0; font-size: 13px; }
.op li b { font-weight: 600; }
.op .flag { color: var(--ink); font-weight: 700; }
.op .foot { margin-top: 16px; padding-top: 10px; border-top: 1px solid var(--rule); font-size: 12px;
  color: var(--ink2); display: flex; justify-content: space-between; flex-wrap: wrap; gap: 6px 20px; }
.op .foot a { color: var(--ink); }
@media (max-width: 760px) {
  .op .steps, .op .cols { grid-template-columns: minmax(0, 1fr); }
  .op .step + .step { border-left: 0; border-top: 1px solid var(--rule); }
}
</style>
"""

BODY = f"""
<div class="op">
  <div class="kicker">One-Page Summary</div>
  <div class="lede">How much could climate change cost a portfolio of power plants and other physical assets, and what
  would that do to the loans secured on them? The tool turns open climate data into the numbers a credit analyst
  works with: expected loss, coverage ratios, climate-adjusted ratings and lifetime expected credit loss.</div>

  <div class="steps">
    <div class="step"><div class="n">1</div><h3>Physical Risk</h3>
      <p>River and coastal floods, cyclone wind, and heat and drought downtime at each asset, from ~1 km open hazard
      maps for today and for SSP2-4.5 and SSP5-8.5 in 2030, 2050 and 2080. Damage curves and flood defences turn
      water depth and wind speed into money.</p>
      <div class="out"><b>Results:</b> expected annual loss, 1-in-100 and 1-in-250 year loss, days offline.</div></div>
    <div class="step"><div class="n">2</div><h3>Transition Risk</h3>
      <p>NGFS Phase 5 carbon prices and fossil generation for India and the world. Fossil plants pay for the carbon
      they cannot pass on, run less as their fuel's generation falls (oldest plants first) and retire when they can
      no longer cover fixed costs.</p>
      <div class="out"><b>Results:</b> carbon cost, lost output, retirements.</div></div>
    <div class="step"><div class="n">3</div><h3>Credit</h3>
      <p>Each plant backs one loan. Climate and transition costs come out of its cash flow, which sets its debt
      service coverage, a climate-adjusted rating and a default probability; lower collateral value raises loss
      given default. Loans amortise, and loss is followed year by year to repayment.</p>
      <div class="out"><b>Results:</b> lifetime expected loss, rating migration, covenant breaches.</div></div>
  </div>

  <div class="cols">
    <div class="col"><h3>What the India Case Study Shows</h3><ul>
      <li><b>Flood risk is concentrated:</b> a handful of coastal and riverside plants carry most of the loss, so it
      is a name-concentration question for a lender.</li>
      <li><b>Physical change arrives late:</b> it grows mostly after 2050, when today's 20-year loans are repaid. It
      matters more for new lending and asset values than for this book.</li>
      <li><b>Transition drives credit loss:</b> its timing and how much carbon cost plants can pass on through their
      contracts decide most of the result.</li></ul></div>
    <div class="col"><h3>Where to Start</h3><ul>
      <li><b>Dashboard:</b> loss at a glance, by hazard, place and scenario.</li>
      <li><b>Credit:</b> lifetime expected loss, ratings and the transition sensitivity table.</li>
      <li><b>Asset Detail:</b> one plant traced from water depth to loan.</li>
      <li><b>Review &amp; Data Quality:</b> what not to trust without a look.</li>
      <li><b>Sidebar:</b> every assumption, live: defences, loan terms, NGFS scenario, pass-through,
      loan book.</li></ul></div>
    <div class="col"><h3>Built on Real Data</h3><ul>
      <li>WRI Aqueduct Floods, FLOPROS defences, JRC damage curves, IRIS cyclones, OS-Climate heat and drought.</li>
      <li>NGFS Phase 5 scenarios (IIASA); WRI Global Power Plant Database.</li>
      <li>Moody's default and recovery rates; CERC power-market data for India.</li></ul></div>
    <div class="col"><h3>Read With Care</h3><ul>
      <li><span class="flag">A screening tool, not an underwriting model.</span> Asset results are indicative;
      portfolio totals are more robust.</li>
      <li>Loan terms, margins, rating thresholds and pass-through rates are stated assumptions; replace them with real
      loan data.</li>
      <li>Rainfall flooding, correlated defaults and insurance are not modelled.</li></ul></div>
  </div>

  <div class="foot"><span>Full method, sources and limitations: the Method tab and the
  <a href="{REPO_URL}" target="_blank">project on GitHub</a>.</span>
  <span>Reopen this page any time from About This Tool in the sidebar.</span></div>
</div>
"""


@st.dialog("Climate Portfolio Stress Tester", width="large", on_dismiss="rerun")
def _dialog() -> None:
    st.markdown(CSS + BODY, unsafe_allow_html=True)
    if st.button("Open the Dashboard", type="primary"):
        st.session_state[INTRO_KEY] = False
        st.rerun()


def show() -> bool:
    """Open the summary on a visitor's first load, and whenever the sidebar button asks for it.

    Returns True on a first load while the summary is open: the caller then skips the stress test, so
    closing the summary (button, X or Esc) reruns at once instead of waiting for the first run to finish.
    ``?intro=off`` in the URL skips the summary (for links that should land straight on the dashboard).
    """
    first_visit = INTRO_KEY not in st.session_state
    if first_visit:
        st.session_state[INTRO_KEY] = st.query_params.get("intro") != "off"
    if not st.session_state[INTRO_KEY]:
        return False
    st.session_state[INTRO_KEY] = False  # any rerun after this one closes it
    _dialog()
    return first_visit
