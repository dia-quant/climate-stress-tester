"""Climate Portfolio Stress Tester - dashboard.

streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import dataclasses
import io
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

APP_DIR = Path(__file__).resolve().parent
HELPER_MODULES = ("glossary", "charts", "theme", "intro", "nerd")  # the app's own modules next to this script


def _reload_code_if_changed() -> None:
    """Re-import the engine and the app's helper modules after their source changes.

    On Streamlit Cloud a push reruns this script, but modules it imported earlier (the ``stresstest``
    engine, and ``charts`` / ``theme`` next to this file) stay cached in the running process. The app
    would then mix new and old code: missing names, stale results, old styling. A hash of all that
    source is kept on ``sys``; when it changes, those modules and every cached result are dropped and
    rebuilt from the new code.
    """
    import hashlib

    digest = hashlib.sha1()
    sources = [*sorted((ROOT / "stresstest").rglob("*.py")), *(APP_DIR / f"{m}.py" for m in HELPER_MODULES)]
    for path in sources:
        digest.update(path.read_bytes())
    current = digest.hexdigest()
    if getattr(sys, "_stresstest_source_hash", None) == current:
        return
    stale = [m for m in sys.modules if m in HELPER_MODULES or m == "stresstest" or m.startswith("stresstest.")]
    for name in stale:
        del sys.modules[name]
    # Results cached by older code (or by a process that predates this check) are dropped too.
    st.cache_data.clear()
    st.cache_resource.clear()
    sys._stresstest_source_hash = current


_reload_code_if_changed()
ENGINE_VERSION = sys._stresstest_source_hash

import charts  # noqa: E402
import glossary  # noqa: E402
import intro  # noqa: E402
import nerd  # noqa: E402
import theme  # noqa: E402

from stresstest import PointCache, PortfolioError, quality, run, validate  # noqa: E402
from stresstest.config import DATA_DIR, DEFAULT_CACHE_PATH, FUTURE_YEARS, SCENARIOS  # noqa: E402
from stresstest.credit import (  # noqa: E402
    CONSTANT_BOOK_END,
    DSCR_SCALE,
    LOAN_BOOKS,
    MASTER_SCALE_SOURCE,
    OUTPUT_RESPONSES,
    TODAY_CLIMATE,
    CreditAssumptions,
    central_model,
    credit_metrics,
    lifetime_credit,
    lifetime_migration,
    migration,
    notches,
    portfolio_credit,
    portfolio_lifetime,
)
from stresstest.engine import REVIEW_EAL_PCT, TOTAL  # noqa: E402
from stresstest.hazards.flood import COASTAL, RETURN_PERIODS, RIVERINE  # noqa: E402
from stresstest.hazards.heat import WORK_LOSS_YEARS  # noqa: E402
from stresstest.hazards.wind import WIND  # noqa: E402
from stresstest.protection import PROTECTION_MODES  # noqa: E402
from stresstest.transition import CARBON_MODELS, MEDIAN, PRICE_UNIT, TRANSITION_NAMES  # noqa: E402
from stresstest.transition import NONE as NO_TRANSITION  # noqa: E402

st.set_page_config(page_title="Climate Portfolio Stress Tester", page_icon=":material/flood:", layout="wide")
theme.inject()
landing = intro.show()  # True while the one-page summary covers a first visit

REPO_BLOB = f"{intro.REPO_URL}/blob/main"

# Every CSV in data/portfolios is offered, largest first; the menu name comes from the file name.
PORTFOLIOS = {
    path.stem.replace("_", " ").title(): path
    for path in sorted((DATA_DIR / "portfolios").glob("*.csv"), key=lambda f: -f.stat().st_size)
}
HORIZONS = [str(y) for y in FUTURE_YEARS]
WORK_LOSS_LAST = str(max(WORK_LOSS_YEARS))
PLOTLY_CONFIG = {"displayModeBar": False}
HAZARD_NAMES = {RIVERINE: "Riverine Flood", COASTAL: "Coastal Flood", WIND: "Cyclone Wind", TOTAL: "All Hazards"}
DAMAGE_HAZARDS = (COASTAL, RIVERINE, WIND)
UPLOAD = "Upload Your Own (CSV)"
# Display labels: standalone phrases in Title Case
METRIC_TITLES = {
    "eal": "Expected Annual Loss",
    "loss_rp100": "1-in-100 Year Event Loss",
    "loss_rp250": "1-in-250 Year Event Loss",
}
PROTECTION_TITLES = {
    "flopros_min": "FLOPROS Minimum (Conservative)",
    "flopros_max": "FLOPROS Maximum (Optimistic)",
    "none": "No Flood Defences",
}


# --------------------------------------------------------------------------- computation


@st.cache_data(show_spinner=False, max_entries=16)
def compute(
    csv_bytes: bytes,
    protection: str,
    dynamic: bool,
    structure_share: float,
    defence_override: float | None,
    raise_ids: tuple[str, ...],
    raise_m: float,
    engine_version: str = "",
):
    """Run the stress test; ``engine_version`` (the engine's source hash) keys the cache to the code."""
    portfolio = validate(pd.read_csv(io.BytesIO(csv_bytes)), default_structure_share=structure_share)
    if defence_override:
        portfolio["flood_protection_rp"] = defence_override
    if raise_ids and raise_m:
        sel = portfolio["asset_id"].isin(raise_ids)
        portfolio.loc[sel, "elevation_m"] = portfolio.loc[sel, "elevation_m"] + raise_m
    return run(portfolio, PointCache(DEFAULT_CACHE_PATH), protection=protection, dynamic_protection=dynamic)


@st.cache_data(show_spinner=False, max_entries=32)
def transition_sensitivity(
    compute_key: tuple,
    _result,
    ca: CreditAssumptions,
    carbon_model: str,
    scenario: str,
    excluded: tuple[str, ...],
    pass_levels: tuple[int, ...],
) -> list[list[float]]:
    """Lifetime expected loss (bps of today's exposure) for every NGFS scenario and pass-through level.

    ``compute_key`` identifies the stress-test result (``_result`` itself is not hashed)."""
    out = []
    for t_key in TRANSITION_NAMES:
        # One model per row, chosen at the user's assumptions and held across pass-through levels.
        model = central_model(_result, ca, t_key) if carbon_model == MEDIAN else carbon_model
        row = []
        for pt in pass_levels:
            a = dataclasses.replace(ca, carbon_pass_through=pt / 100)
            metrics = credit_metrics(_result, a, transition=t_key, carbon_model=model)
            loans, _ = lifetime_credit(metrics, a, t_key, model)
            life = portfolio_lifetime(loans, set(excluded)).set_index("scenario")
            row.append(float(life.at[scenario, "lifetime_el_bps"]))
        out.append(row)
    return out


def coverage_text(pf: pd.DataFrame) -> str:
    """Describe a portfolio from its own data, so any CSV gets an accurate footer."""
    countries = pf["country"].fillna(pf["region"]).value_counts()
    where = (
        countries.index[0]
        if len(countries) == 1
        else f"{len(countries)} countries, led by " + ", ".join(countries.index[:3])
    )
    types = pf["asset_type"].value_counts()
    kinds = ", ".join(f"{n} {t}" for t, n in types.items())
    return f"{len(pf)} assets in {where} ({kinds})."


def fmt_money(v: float, unit: str) -> str:
    prefix = f"{unit} " if unit else ""
    v = v + 0.0 if abs(v) >= 0.5 else 0.0  # no "-0"
    for div, suffix in ((1e9, "bn"), (1e6, "M"), (1e3, "k")):
        if abs(v) >= div:
            return f"{prefix}{v / div:,.{0 if abs(v) / div >= 100 else 1}f}{suffix}"
    return f"{prefix}{v:,.0f}"


def linked_portfolio() -> int:
    """Index of the portfolio a link asks for, e.g. ``?portfolio=india`` (any word of its file name)."""
    wanted = st.query_params.get("portfolio", "").strip().lower()
    if wanted:
        for i, path in enumerate(PORTFOLIOS.values()):
            if wanted in path.stem.lower().split("_") or wanted == path.stem.lower():
                return i
    return 0


# --------------------------------------------------------------------------- sidebar: portfolio & assumptions

with st.sidebar:
    if st.button("About This Tool", width="stretch"):
        st.session_state[intro.INTRO_KEY] = True
        st.rerun()
    nerd.toggle()
    st.header("Portfolio")
    choice = st.radio("Portfolio", [*PORTFOLIOS, UPLOAD], index=linked_portfolio(), label_visibility="collapsed")
    if choice == UPLOAD:
        upload = st.file_uploader(
            "Portfolio CSV", type="csv", help="Required columns: asset_id, lat, lon, value, asset_type."
        )
        st.caption(
            "Optional columns: name, currency, structure_share, elevation_m, flood_protection_rp, work_intensity, "
            "annual_labour_cost, annual_cooling_cost. New locations are fetched from the open hazard "
            "store (about 10–20 s) and cached."
        )
        if upload is None:
            st.info("Upload a portfolio to start, or pick one of the included portfolios.")
            st.stop()
        csv_bytes = upload.getvalue()
    else:
        csv_bytes = PORTFOLIOS[choice].read_bytes()
    try:
        preview = validate(pd.read_csv(io.BytesIO(csv_bytes)))
    except UnicodeDecodeError:
        st.error("Portfolio problem: the file is not a UTF-8 text CSV. Re-save it as 'CSV UTF-8' and upload again.")
        st.stop()
    except (PortfolioError, ValueError) as err:  # pandas parse errors are ValueErrors
        st.error(f"Portfolio problem: {err}")
        st.stop()

    st.header("Assumptions")
    st.caption(
        "Most influential first: ordered by how far each can move lifetime credit loss. Hover the ? beside a name "
        "for what it means, why you might change it and what that would reflect. Loan and plant figures are "
        "illustrative, used where the portfolio has none."
    )
    transition = st.selectbox(
        "Transition Scenario",
        list(TRANSITION_NAMES),
        index=list(TRANSITION_NAMES).index("current_policies"),
        format_func=TRANSITION_NAMES.get,
        help=glossary.assumption_help("transition", "NGFS Phase 5 (Nov 2024)."),
    )
    ca_tariff = st.number_input(
        "Power Tariff (per MWh)",
        10.0,
        300.0,
        60.0,
        5.0,
        help=glossary.assumption_help("tariff", "Applies to assets with a capacity_mw column."),
    )
    protection = st.selectbox(
        "Default Flood Defences",
        list(PROTECTION_MODES),
        format_func=PROTECTION_TITLES.get,
        help=glossary.assumption_help("protection", "Used where the portfolio gives no flood_protection_rp."),
    )
    carbon_model = st.selectbox(
        "NGFS Model",
        list(CARBON_MODELS),
        format_func=CARBON_MODELS.get,
        help=glossary.assumption_help("carbonModel"),
    )
    ca_sizing = st.slider("Debt Sizing DSCR", 1.20, 2.00, 1.50, 0.05, help=glossary.assumption_help("sizing"))
    ca_ltv = st.slider("LTV Cap", 0.30, 0.80, 0.60, 0.05, help=glossary.assumption_help("ltv"))
    ca_pass = st.slider(
        "Pass-Through Under Long-Term Contracts (%)", 0, 100, 80, 5, help=glossary.assumption_help("passContract")
    )
    ca_insured = st.slider(
        "Insured Share of Physical Damage (%)", 0, 100, 0, 5, help=glossary.assumption_help("insured")
    )
    ca_tenor = st.slider(
        "Loan Tenor (Years)",
        5,
        30,
        20,
        help=glossary.assumption_help(
            "tenor", "A portfolio column loan_start_year sets an earlier start for existing loans."
        ),
    )
    loan_book_choice = st.selectbox(
        "Loan Book Over Time", list(LOAN_BOOKS), format_func=LOAN_BOOKS.get, help=glossary.assumption_help("loanBook")
    )
    constant_book = loan_book_choice == "constant"
    with st.expander("Smaller Effects (8)"):
        ca_disc = st.slider("Discount Rate (%)", 3.0, 15.0, 9.0, 0.5, help=glossary.assumption_help("discount"))
        ca_contracted = st.slider(
            "Share Sold Under Long-Term Contracts (%)",
            0,
            100,
            87,
            1,
            help=glossary.assumption_help(
                "contracted",
                "Source: CERC, Report on Short-term Power Market in India 2024-25, Table 9. A portfolio column "
                "contracted_share sets it per plant.",
            ),
        )
        ca_life = st.slider("Remaining Asset Life (Years)", 5, 40, 25, help=glossary.assumption_help("life"))
        ca_rate = st.slider("Interest Rate (%)", 4.0, 15.0, 8.5, 0.5, help=glossary.assumption_help("rate"))
        output_response = st.selectbox(
            "Fossil Plant Output",
            list(OUTPUT_RESPONSES),
            format_func=OUTPUT_RESPONSES.get,
            help=glossary.assumption_help("outputResponse"),
        )
        ca_pass_merchant = st.slider(
            "Pass-Through on Open-Market Sales (%)", 0, 100, 30, 5, help=glossary.assumption_help("passMarket")
        )
        dynamic = st.toggle(
            "Defences Keep Their Height as Floods Worsen", value=True, help=glossary.assumption_help("dynamic")
        )
        structure_share = st.slider(
            "Damageable Share of Value (Where Blank)", 0.1, 1.0, 1.0, 0.05, help=glossary.assumption_help("structure")
        )
    volume_response = output_response != "fixed"

    st.header("Adaptation Measures")
    st.caption("Test protective investments. Headline figures show the change against no adaptation.")
    override_on = st.checkbox(
        "Upgrade Flood Defences Across the Portfolio",
        help="Raise every asset's flood defence to one standard, to see how much loss a defence programme avoids.",
    )
    defence_override = (
        float(
            st.select_slider(
                "Defence Standard (Return Period, Years)",
                [10, 25, 50, 100, 250, 500, 1000],
                value=100,
                help="The rarest flood the upgraded defences hold back: 100 means a flood with a 1% chance a year.",
            )
        )
        if override_on
        else None
    )
    raise_ids = tuple(
        st.multiselect(
            "Elevate Selected Assets",
            preview["asset_id"],
            placeholder="Select Assets",
            format_func=lambda a: preview.set_index("asset_id").at[a, "name"],
            help="Raise chosen plants above the flood plain (e.g. on a plinth) to see the loss avoided.",
        )
    )
    raise_m = (
        st.slider(
            "Elevation Increase (m)",
            0.0,
            3.0,
            1.0,
            0.25,
            help="Flood depth at the site falls by this much; shallow floods then do no damage.",
        )
        if raise_ids
        else 0.0
    )

    st.header("Reporting")
    include_flagged = st.toggle(
        "Include Flagged Assets in Credit Totals", value=False, help=glossary.assumption_help("includeFlagged")
    )

if landing:  # the stress test starts when the summary closes, so closing it is instant
    st.stop()

try:
    with st.spinner("Running the stress test…"):
        result = compute(
            csv_bytes, protection, dynamic, structure_share, defence_override, raise_ids, raise_m, ENGINE_VERSION
        )
        whatif_active = bool(defence_override or (raise_ids and raise_m))
        reference = (
            compute(csv_bytes, protection, dynamic, structure_share, None, (), 0.0, ENGINE_VERSION)
            if whatif_active
            else None
        )
except PortfolioError as err:
    st.error(f"Portfolio problem: {err}")
    st.stop()

portfolio = result.portfolio
unit = str(portfolio["currency"].iloc[0])  # from the file, one currency per portfolio
total_value = float(portfolio["value"].sum())
names = portfolio.set_index("asset_id")["name"]

# --------------------------------------------------------------------------- masthead & filter row

masthead_slot = st.empty()
f1, f2, f3 = st.columns([1, 1, 2])
scenario = f1.selectbox(
    "Scenario",
    ["ssp585", "ssp245"],
    format_func=lambda s: f"{charts.SCENARIO_NAMES[s]} ({SCENARIOS[s].warming_2100} by 2100)",
)
horizon = f2.selectbox("Horizon", HORIZONS[::-1])
metric = f3.radio("Loss Metric", ["eal", "loss_rp100", "loss_rp250"], format_func=METRIC_TITLES.get, horizontal=True)
is_eal = metric == "eal"

with masthead_slot.container():
    theme.masthead(f"Climate risk : {charts.SCENARIO_NAMES[scenario]} · {horizon}")
st.markdown(
    f'<div class="note" style="margin:-4px 0 10px 0">{theme.term(scenario)} reaches '
    f"{theme.esc(SCENARIOS[scenario].warming_2100)} by 2100 (IPCC AR6 best estimate): "
    f"{theme.esc(SCENARIOS[scenario].ngfs)}.</div>",
    unsafe_allow_html=True,
)

totals = result.totals
flood_totals = totals[(totals["hazard"] == TOTAL) & (totals["metric"] == metric)]
sel_total = flood_totals[(flood_totals["scenario"] == scenario) & (flood_totals["horizon"] == horizon)].iloc[0]
flagged_share = (sel_total["central_under_review"] / sel_total["central"]) if sel_total["central"] > 0 else 0.0
base_total = flood_totals[flood_totals["scenario"] == "baseline"].iloc[0]

assets = result.assets
flagged_ids = set(result.review["asset_id"])
sel_assets = assets[
    (assets["hazard"] == TOTAL)
    & (assets["metric"] == metric)
    & (assets["scenario"] == scenario)
    & (assets["horizon"] == horizon)
].copy()
sel_assets["name"] = sel_assets["asset_id"].map(names)
sel_assets["flagged"] = sel_assets["asset_id"].isin(flagged_ids)
exposed = sel_assets[sel_assets["central"] > 0]
top10_share = (exposed.nlargest(10, "central")["central"].sum() / exposed["central"].sum() * 100) if len(exposed) else 0
metric_word = METRIC_TITLES[metric]

whatif_note = None
if reference is not None:
    ref = reference.totals
    ref_row = ref[
        (ref["hazard"] == TOTAL)
        & (ref["metric"] == metric)
        & (ref["scenario"] == scenario)
        & (ref["horizon"] == horizon)
    ].iloc[0]
    whatif_note = f"{fmt_money(sel_total.central - ref_row.central, unit)} vs. No Adaptation"

qmatrix = quality.check_matrix(result)
credit_assumptions = CreditAssumptions(
    ltv=ca_ltv,
    sizing_dscr=ca_sizing,
    loan_tenor_years=ca_tenor,
    interest_rate=ca_rate / 100,
    tariff_per_mwh=ca_tariff,
    insured_share=ca_insured / 100,
    asset_life_years=ca_life,
    discount_rate=ca_disc / 100,
    carbon_pass_through=ca_pass / 100,
    merchant_pass_through=ca_pass_merchant / 100,
    contracted_share=ca_contracted / 100,
    output_response=output_response,
    loan_book=loan_book_choice,
)
credit = credit_metrics(result, credit_assumptions, transition=transition, carbon_model=carbon_model)
credit_excluded = set() if include_flagged else flagged_ids
life_loans, life_years = lifetime_credit(credit, credit_assumptions, transition, carbon_model)
life = portfolio_lifetime(life_loans, credit_excluded).set_index("scenario")


def physical_only_bps() -> float:
    """Lifetime loss in the chosen climate scenario without any carbon transition (for the key findings)."""
    if transition == NO_TRANSITION:
        return float(life.loc[scenario, "lifetime_el_bps"])
    c0 = credit_metrics(result, credit_assumptions, transition=NO_TRANSITION, carbon_model=carbon_model)
    loans0, _ = lifetime_credit(c0, credit_assumptions, NO_TRANSITION, carbon_model)
    return float(portfolio_lifetime(loans0, credit_excluded).set_index("scenario").loc[scenario, "lifetime_el_bps"])


COMPUTE_KEY = (
    hash(csv_bytes),
    protection,
    dynamic,
    structure_share,
    defence_override,
    raise_ids,
    raise_m,
    ENGINE_VERSION,
)
metric_term = {"eal": "eal", "loss_rp100": "rp100", "loss_rp250": "rp250"}[metric]
trend = sel_total.central / base_total.central if base_total.central > 0 else float("nan")


def times(x: float) -> str:
    return f"{x:.0f}×" if x >= 10 else f"{x:.1f}×"


def key_findings() -> str:
    """Three plain sentences for the current settings: the physical trend, where the loss sits, and what drives
    the credit loss (today's credit risk, then the scenario's climate change, then the carbon transition)."""
    t = theme.term
    word = "Losses" if is_eal else "Event losses"
    if trend != trend:
        head1 = f"Losses appear by {horizon} where there are none today."
    elif trend >= 1.1:
        head1 = f"{word} grow {times(trend)} by {horizon}."
    elif trend <= 0.9:
        head1 = f"{word} fall by {horizon}."
    else:
        head1 = f"{word} barely change by {horizon}."
    what = (
        t("eal", "expected annual loss")
        if is_eal
        else "a " + t(metric_term, f"{'1-in-100' if metric == 'loss_rp100' else '1-in-250'} year event")
    )
    f1 = (
        f"<strong>{theme.esc(head1)}</strong>Under {t(scenario)}, {what} goes from {base_total.central_pct:.2f}% of "
        f"portfolio value today ({theme.esc(fmt_money(base_total.central, unit))}) to {sel_total.central_pct:.2f}% "
        f"in {horizon} ({theme.esc(fmt_money(sel_total.central, unit))}). Across climate models, damage curves and "
        f"flood defences it could be anywhere from {sel_total.combined_low_pct:.2f}% to "
        f"{sel_total.combined_high_pct:.2f}%."
    )

    n_exposed, n_all = len(exposed), len(portfolio)
    if n_exposed <= 10:
        head2 = f"Only {n_exposed} of {n_all} holdings face any loss."
    elif top10_share >= 50:
        head2 = f"Ten plants carry {top10_share:.0f}% of the loss."
    else:
        head2 = f"The loss is spread across {n_exposed} plants."
    f2 = f"<strong>{theme.esc(head2)}</strong>"
    if n_exposed > 10:
        f2 += f"{n_exposed} of {n_all} holdings face any loss and the ten most exposed carry {top10_share:.0f}%. "
    if n_exposed:
        lead = exposed.nlargest(1, "central").iloc[0]
        f2 += f"{theme.esc(lead['name'])} alone is {lead['central'] / exposed['central'].sum() * 100:.0f}%. "
    hz = totals[
        (totals["metric"] == metric)
        & (totals["hazard"] != TOTAL)
        & (totals["scenario"] == scenario)
        & (totals["horizon"] == horizon)
    ]
    if hz["central"].sum() > 0:
        top_hz = hz.loc[hz["central"].idxmax()]
        f2 += f"{HAZARD_NAMES[top_hz['hazard']]} causes {top_hz['central'] / hz['central'].sum() * 100:.0f}% of it. "
    n_flag = result.review["asset_id"].nunique()
    if n_flag:
        f2 += f"{n_flag} {'asset' if n_flag == 1 else 'assets'} {t('flagged', 'flagged for review')}"
        if flagged_share >= 0.005:
            f2 += f" {'accounts' if n_flag == 1 else 'account'} for {flagged_share:.0%} of the loss"
        f2 += f"; check {'it' if n_flag == 1 else 'them'} before relying on the totals."
        if not include_flagged:
            f2 += " The credit finding below leaves them out."

    total = float(life.loc[scenario, "lifetime_el_bps"])
    plain = float(life.loc[TODAY_CLIMATE, "lifetime_el_bps"])  # today's climate path carries no transition
    phys_only = physical_only_bps()
    d_trans, d_phys = total - phys_only, phys_only - plain

    def adds(v: float) -> str:
        return f"adds {round(v):,}" if round(v) >= 0 else f"takes off {round(-v):,}"

    if abs(d_trans) + abs(d_phys) < 0.1 * total:
        head3 = "Climate adds little to the credit loss."
    elif d_trans > d_phys:
        head3 = "The carbon transition, not physical damage, drives the climate part of the credit loss."
    else:
        head3 = "Physical climate change, not the carbon transition, drives the climate part of the credit loss."
    when = f"Staying lent to these plants to {CONSTANT_BOOK_END}" if constant_book else "Over the loans' life"
    trans_part = (
        f"no {t('transition', 'transition')} scenario is selected, and"
        if transition == NO_TRANSITION
        else f"the {theme.esc(TRANSITION_NAMES[transition].replace('NGFS ', ''))} {t('transition', 'transition')} "
        f"{adds(d_trans)} and"
    )
    f3 = (
        f"<strong>{theme.esc(head3)}</strong>{when}, lenders can expect to lose {t('bps', f'{total:,.0f} bps')} "
        f"({total / 100:.1f}% of the money lent, {theme.esc(fmt_money(float(life.loc[scenario, 'lifetime_el']), unit))}"
        f"). About {plain:,.0f} bps is ordinary credit risk at today's climate with no carbon price; {trans_part} "
        f"{charts.SCENARIO_NAMES[scenario]} climate change {adds(d_phys)}. Details in the Credit tab."
    )
    return f'<ol class="findings"><li>{f1}</li><li>{f2}</li><li>{f3}</li></ol>'


def nerd_values() -> dict[str, str]:
    """Live numbers for nerd mode's placeholders, and a headline per step for its map (only when it is on)."""
    if not nerd.enabled():
        return {}

    def total(m: str) -> pd.Series:
        t = totals[(totals["hazard"] == TOTAL) & (totals["metric"] == m)]
        return t[(t["scenario"] == scenario) & (t["horizon"] == horizon)].iloc[0]

    def share(x: float) -> str:
        return f"{x:.0%}" if x == x else "–"

    v = {
        "scen": charts.SCENARIO_NAMES[scenario],
        "horizon": horizon,
        "trans": TRANSITION_NAMES[transition],
        "metric": "expected annual loss",
        "defence_mode": PROTECTION_TITLES[protection]
        + (", defences holding their height" if dynamic else ", defences raised in step"),
        "flagged": str(result.review["asset_id"].nunique()),
    }
    eal = total("eal")
    v["eal"], v["eal_pct"] = fmt_money(eal.central, unit), f"{eal.central_pct:.2f}%"
    rp = 250 if metric == "loss_rp250" else 100
    v["rp"], v["event"] = f"1-in-{rp}", fmt_money(total(f"loss_rp{rp}").central, unit)
    v["central_pct"] = f"{sel_total.central_pct:.2f}%"
    v["comb_lo"], v["comb_hi"] = f"{sel_total.combined_low_pct:.2f}%", f"{sel_total.combined_high_pct:.2f}%"
    w = exposed["central"] / exposed["central"].sum() if len(exposed) else pd.Series(dtype=float)
    hhi = float((w**2).sum()) if len(w) else float("nan")
    v["hhi"] = f"{hhi:.3f}" if hhi == hhi else "–"
    v["n_eff"] = f"{1 / hhi:.1f}" if hhi == hhi else "–"
    v["n_exposed"], v["top10"] = str(len(exposed)), f"{top10_share:.0f}%"
    v["cdd"], v["wl"] = "n/a", "n/a (reported to 2050)"
    if result.heat is not None and len(result.heat.totals):
        ht = result.heat.totals.set_index(["scenario", "horizon", "metric"])
        if (scenario, horizon, "cdd_change_pct") in ht.index:
            x = float(ht.loc[(scenario, horizon, "cdd_change_pct"), "central"])
            v["cdd"] = f"{'+' if x >= 0 else '−'}{abs(x):.0f}%"
        if (scenario, horizon, "work_loss_change_pp") in ht.index:
            x = float(ht.loc[(scenario, horizon, "work_loss_change_pp"), "central"])
            v["wl"] = f"{'+' if x >= 0 else '−'}{abs(x):.1f} pp"

    pc = portfolio_credit(credit, credit_excluded).set_index(["scenario", "horizon"])
    now, fut = pc.loc[("baseline", "baseline")], pc.loc[(scenario, horizon)]
    ls = life.loc[scenario]
    v["life_bps"], v["life_money"] = f"{ls['lifetime_el_bps']:,.0f}", fmt_money(float(ls["lifetime_el"]), unit)
    v["life_pd"] = share(float(ls["lifetime_pd"]))
    used = credit["ngfs_model"].dropna()
    v["model"] = str(used.iloc[0]) if len(used) else "none (no transition scenario)"
    v["ead_today"] = fmt_money(float(now["ead"]), unit)
    loans_live = int(fut["loans"])
    any_live = loans_live > 0
    v["loans"], v["breaches"] = str(loans_live), str(int(fut["event_breaches"]))
    v["dscr_line"] = (
        f"In {horizon}, {int(fut['dscr_below_1'])} of the {loans_live} loans still outstanding cannot cover their "
        "payments in an average year (DSCR below 1×)."
        if any_live
        else f"Today's loans are all repaid before {horizon}, so the year-by-year path below carries the risk."
    )
    v["phys_cost"], v["trans_cost"] = (
        fmt_money(float(fut["physical_cost"]), unit),
        fmt_money(float(fut["transition_cost"]), unit),
    )
    v["carbon_cost"], v["util"] = fmt_money(float(fut["carbon_cost"]), unit), share(float(fut["fossil_utilisation"]))
    v["retired"], v["outstanding"] = str(int(fut["retired"])), share(float(fut["outstanding_share"]))
    live = credit[
        (credit["scenario"] == scenario)
        & (credit["horizon"] == horizon)
        & credit["outstanding"]
        & ~credit["asset_id"].isin(credit_excluded)
    ]
    ead = float(live["ead"].sum())
    v["lgd"] = share(float((live["lgd"] * live["ead"]).sum()) / ead) if ead > 0 else "none outstanding"
    table = (
        migration(credit, scenario, horizon, credit_excluded)
        if any_live
        else lifetime_migration(credit, life_loans, scenario, credit_excluded)
    )
    m = table.to_numpy()
    v["downgraded"] = str(int(sum(m[j, k] for j in range(m.shape[0]) for k in range(m.shape[1]) if k > j)))
    v["migration_when"] = (
        f"in {charts.SCENARIO_NAMES[scenario]} {horizon}" if any_live else "at their worst before repayment"
    )
    total_bps = float(ls["lifetime_el_bps"])
    plain = float(life.loc[TODAY_CLIMATE, "lifetime_el_bps"])
    phys_only = physical_only_bps()

    def signed(x: float) -> str:
        return f"{'+' if x >= 0 else '−'}{abs(x):,.0f}"

    v["plain"], v["d_phys"], v["d_trans"] = f"{plain:,.0f}", signed(phys_only - plain), signed(total_bps - phys_only)
    heads = {
        "lifetime": f"{v['life_bps']} bps",
        "pd": f"{v['life_pd']} lifetime",
        "migration": f"{v['downgraded']} downgraded",
        "dscr": f"{v['breaches']} event-year breaches",
        "loan": v["ead_today"],
        "cost": f"{v['phys_cost']} + {v['trans_cost']}",
        "eal": f"{v['eal']} ({v['eal_pct']})",
        "damage": "JRC, Eberenz",
        "defences": PROTECTION_TITLES[protection].split(" (")[0],
        "uncertainty": f"{v['comb_lo']}–{v['comb_hi']}",
        "concentration": f"N_eff {v['n_eff']}",
        "flags": f"{v['flagged']} flagged",
        "event": v["event"],
        "downtime": "days a year",
        "heat": f"CDD {v['cdd']}",
        "transition": v["trans_cost"],
        "ngfs_model": v["model"],
        "sensitivity": "8 × 4 runs",
        "lgd": v["lgd"],
        "ead": f"{v['outstanding']} outstanding",
        "globe": "website only",
    }
    v.update({f"h_{k}": x for k, x in heads.items()})
    return v


NERD = nerd_values()

tab_dash, tab_credit, tab_assets, tab_detail, tab_heat, tab_review, tab_method = st.tabs(
    ["Dashboard", "Credit", "Assets", "Asset Detail", "Heat", "Review & Data Quality", "Method"]
)

# --------------------------------------------------------------------------- Dashboard

with tab_dash:
    if nerd.enabled():
        with st.container(border=True, key="panel-maths-map"):
            theme.panel_header("The Maths, Top Down", "Nerd Mode")
            nerd.tree(NERD)
    with st.container(border=True, key="panel-findings"):
        theme.panel_header("Key Findings", f"{charts.SCENARIO_NAMES[scenario]} · {horizon}")
        st.markdown(key_findings(), unsafe_allow_html=True)
        nerd.block(["lifetime"], NERD, key="findings")
    row1_left, row1_right = st.columns([5, 7], gap="small")
    with row1_left, st.container(border=True, key="panel-glance"):
        theme.panel_header("Numbers at a Glance", metric_word)
        change_pp = sel_total.central_pct - base_total.central_pct
        n_flagged = result.review["asset_id"].nunique()
        low, high = sel_total.combined_low_pct, sel_total.combined_high_pct
        theme.kpi_rows(
            [
                (
                    f"[[{metric_term}|{'Annual' if is_eal else 'Event'} loss]] ({unit})",
                    "loss",
                    fmt_money(sel_total.central, ""),
                    whatif_note
                    or (
                        ("Per Year, Central Estimate" if is_eal else "Sum Over Assets: Upper Bound")
                        + (f" · {times(trend)} Today's {fmt_money(base_total.central, '')}" if trend == trend else "")
                    ),
                ),
                (
                    "Share of value",
                    "pct",
                    f"{sel_total.central_pct:.2f}%",
                    f"{change_pp:+.2f} [[pp|pp]] vs. Today"
                    + (
                        f" · The Whole Portfolio Every {100 / sel_total.central_pct:,.0f} Years"
                        if is_eal and sel_total.central_pct > 0
                        else ""
                    )
                    + (f" · {flagged_share:.0%} From Flagged Assets" if flagged_share >= 0.005 else ""),
                ),
                (
                    "[[uncertainty|Range, all sources]]",
                    "range",
                    f"{low:.2f}–{high:.2f}%",
                    f"High End {times(high / low)} the Low: Treat the Central Figure as Indicative"
                    if low > 0
                    else None,
                ),
                (
                    "Assets with loss",
                    "pin",
                    f"{len(exposed)} / {len(portfolio)}",
                    f"Top 10 Carry {top10_share:.0f}%"
                    + (": a Few Sites Drive the Result" if top10_share >= 50 else ""),
                ),
                (
                    "[[flagged|Flagged for review]]",
                    "flag",
                    f"{n_flagged}",
                    "Check Them in Review & Data Quality Before Relying on Totals" if n_flagged else "None",
                ),
            ]
        )
        nerd.block(["eal" if is_eal else "event", "uncertainty", "concentration"], NERD, key="glance")

    with row1_right, st.container(border=True, key="panel-breakdown"):
        theme.panel_header("Loss Breakdown", f"{charts.SCENARIO_NAMES[scenario]} · {horizon}")
        with st.container():
            by_hz = totals[
                (totals["metric"] == metric)
                & (totals["hazard"] != TOTAL)
                & (
                    ((totals["scenario"] == scenario) & (totals["horizon"] == horizon))
                    | (totals["scenario"] == "baseline")
                )
            ]
            now = by_hz[by_hz["scenario"] == scenario].set_index("hazard")
            today = by_hz[by_hz["scenario"] == "baseline"].set_index("hazard")
            total_central = now["central"].sum()
            st.markdown('<div class="subhead">By Hazard</div>', unsafe_allow_html=True)
            theme.segmented_bar(
                [
                    (
                        HAZARD_NAMES[h],
                        (now.at[h, "central"] / total_central) if total_central else 0,
                        theme.HAZARD_COLOURS[h],
                    )
                    for h in DAMAGE_HAZARDS
                    if h in now.index
                ]
            )
            theme.ledger(
                ["Hazard", "% of Loss", "Today", horizon],
                [
                    [
                        theme.swatch(theme.HAZARD_COLOURS[h]) + theme.esc(HAZARD_NAMES[h]),
                        f"{(now.at[h, 'central'] / total_central * 100) if total_central else 0:.0f}%",
                        f"{today.at[h, 'central_pct']:.3f}%",
                        f"{now.at[h, 'central_pct']:.3f}%",
                    ]
                    for h in DAMAGE_HAZARDS
                    if h in now.index
                ],
                numeric={1, 2, 3},
                raw_html={0},
            )
            st.markdown(
                '<div class="note" style="margin-top:8px">Today and future columns: loss as % of portfolio '
                "value.</div>",
                unsafe_allow_html=True,
            )
        with st.container():
            st.markdown(
                '<div class="subhead" style="margin-top:18px">Where the Uncertainty Comes From</div>',
                unsafe_allow_html=True,
            )
            src = result.sources[
                (result.sources["scenario"] == scenario)
                & (result.sources["horizon"] == horizon)
                & (result.sources["metric"] == metric)
            ]
            st.plotly_chart(charts.source_ranges(src, total_value), width="stretch", config=PLOTLY_CONFIG)
            st.markdown(
                '<div class="note">Each bar varies one assumption; the black tick is the central estimate.</div>',
                unsafe_allow_html=True,
            )
        nerd.block(["damage", "uncertainty"], NERD, key="breakdown")

    row2_left, row2_right = st.columns([7, 5], gap="small")
    with row2_left, st.container(border=True, key="panel-map"):
        theme.panel_header("Asset Locations", f"Shade: {metric_word}")
        m = sel_assets.merge(portfolio[["asset_id", "lat", "lon", "value"]], on="asset_id")
        # A web map: it fills the panel at any screen size. Height matches the 14-row ledger beside it.
        # Zoom is chosen for a narrow panel, so every asset stays in view on smaller screens.
        st.pydeck_chart(charts.asset_map(m, metric_word.lower(), width=330), height=540)
        st.markdown(charts.map_legend_html(metric_word), unsafe_allow_html=True)
        nerd.block(["eal"], NERD, key="map")
    with row2_right, st.container(border=True, key="panel-ledger"):
        theme.panel_header("Most Exposed Assets")
        top = sel_assets.sort_values("central", ascending=False)
        shown = top.head(14)
        rest = top.iloc[14:]
        loss_total = top["central"].sum()
        rows = [
            [
                f'<span title="{theme.esc(r.name)}">{theme.esc(r.name)}</span>',
                f"{r.central_pct:.2f}%",
                f"{(r.central / loss_total * 100) if loss_total else 0:.1f}%",
            ]
            for r in shown.itertuples()
        ]
        if len(rest):
            rows.append(
                [
                    f'<span class="muted">Other {len(rest)} assets</span>',
                    "",
                    f"{(rest['central'].sum() / loss_total * 100) if loss_total else 0:.1f}%",
                ]
            )
        theme.ledger(
            ["Asset", "% of Value", "% of Loss"],
            rows,
            numeric={1, 2},
            raw_html={0},
            flagged_rows={i for i, r in enumerate(shown.itertuples()) if r.flagged},
            tight=True,
        )
        st.markdown('<div class="note" style="margin-top:6px">Red: flagged for review.</div>', unsafe_allow_html=True)
        nerd.block(["concentration", "flags"], NERD, key="ledger")

    row3_left, row3_right = st.columns([7, 5], gap="small")
    with row3_left, st.container(border=True, key="panel-time"):
        theme.panel_header(f"{metric_word} over time", "% of portfolio value")
        band = st.radio(
            "Shaded range",
            ["combined", "climate"],
            label_visibility="collapsed",
            horizontal=True,
            format_func={"combined": "All Sources", "climate": "Climate Models Only"}.get,
        )
        st.plotly_chart(charts.trajectory(flood_totals, band=band), width="stretch", config=PLOTLY_CONFIG)
        with st.expander("Table View"):
            st.dataframe(
                flood_totals[
                    [
                        "scenario",
                        "horizon",
                        "low_pct",
                        "central_pct",
                        "high_pct",
                        "combined_low_pct",
                        "combined_high_pct",
                    ]
                ].round(3),
                hide_index=True,
                width="stretch",
            )
        nerd.block(["uncertainty", "defences"], NERD, key="time")
    with row3_right, st.container(border=True, key="panel-heat"):
        theme.panel_header("Heat", "Operating Cost Pressure")
        if result.heat is not None and len(result.heat.totals):
            ht_all = result.heat.totals
            ht = ht_all.set_index(["scenario", "horizon", "metric"])

            def heat_value(metric_name: str, fmt: str, h: str) -> tuple[str, str]:
                key = (scenario, h, metric_name)
                if key not in ht.index:
                    return "n/a", "No data for this horizon"
                r = ht.loc[key]
                return fmt.format(r.central), f"Models {fmt.format(r.low)} to {fmt.format(r.high)}"

            wl_h = horizon if (scenario, horizon, "work_loss_change_pp") in ht.index else WORK_LOSS_LAST
            wl, wl_note = heat_value("work_loss_change_pp", "{:+.1f} pp", wl_h)
            cdd, cdd_note = heat_value("cdd_change_pct", "{:+.0f}%", horizon)
            theme.tiles(
                [
                    ("[[work_loss|Work Hours Lost]]", wl, f"Change to {wl_h} · {wl_note}", False),
                    ("[[cdd|Cooling Demand]]", cdd, f"Change to {horizon} · {cdd_note}", False),
                ]
            )
            # Cooling demand runs to the last horizon, so it carries the trend chart.
            t = ht_all[ht_all["metric"] == "cdd_change_pct"].rename(
                columns={"central": "central_pct", "low": "low_pct", "high": "high_pct"}
            )
            t = t.assign(combined_low_pct=t["low_pct"], combined_high_pct=t["high_pct"])
            base_row = pd.DataFrame(
                [
                    dict.fromkeys(["central_pct", "low_pct", "high_pct", "combined_low_pct", "combined_high_pct"], 0.0)
                    | {"scenario": "baseline", "horizon": "baseline"}
                ]
            )
            fig = charts.trajectory(pd.concat([base_row, t], ignore_index=True), band="climate", unit="%", height=250)
            fig.update_yaxes(title_text="Cooling Demand Change (%)")
            st.plotly_chart(fig, width="stretch", config=PLOTLY_CONFIG)
            st.markdown(
                '<div class="note">Changes are measured against each climate model\'s own historical run and '
                "value-weighted. Work hours assume un-cooled conditions. Details in the Heat tab.</div>",
                unsafe_allow_html=True,
            )
        else:
            st.markdown('<div class="note">No heat results.</div>', unsafe_allow_html=True)
        nerd.block(["heat"], NERD, key="heat")

# --------------------------------------------------------------------------- Credit

with tab_credit:
    pc = portfolio_credit(credit, credit_excluded).set_index(["scenario", "horizon"])
    c_now = pc.loc[("baseline", "baseline")]
    c_fut = pc.loc[(scenario, horizon)]
    scen_word = f"{charts.SCENARIO_NAMES[scenario]} {horizon}"
    trans_word = TRANSITION_NAMES[transition].replace("NGFS ", "")
    life_s, life_ref = life.loc[scenario], life.loc[TODAY_CLIMATE]
    live_loans = life_loans[(life_loans["scenario"] == TODAY_CLIMATE) & ~life_loans["asset_id"].isin(credit_excluded)]
    repaid_by = int(np.ceil(live_loans["maturity"].max())) if len(live_loans) else None
    any_live = c_fut["loans"] > 0
    excluded_ead = credit[(credit["scenario"] == "baseline") & credit["asset_id"].isin(credit_excluded)]["ead"].sum()
    theme.tiles(
        [
            (
                "[[ead|Exposure]] Today",
                fmt_money(c_now["ead"], unit),
                f"{int(c_now['loans'])} loans, "
                + (f"held constant to {CONSTANT_BOOK_END}" if constant_book else f"repaid by {repaid_by}")
                + (f" · {fmt_money(excluded_ead, unit)} flagged, excluded" if credit_excluded else ""),
                False,
            ),
            (
                f"[[lifetime_el|Expected Loss]] to {CONSTANT_BOOK_END}"
                if constant_book
                else "[[lifetime_el|Lifetime Expected Loss]]",
                f"{life_s['lifetime_el_bps']:,.0f} bps",
                f"{life_s['lifetime_el_bps'] / 100:.1f}% of the money lent "
                f"({fmt_money(life_s['lifetime_el'], unit)}) · "
                f"{life_ref['lifetime_el_bps']:,.0f} [[bps|bps]] at today's "
                + (
                    "climate · discounted, book held constant"
                    if constant_book
                    else f"climate · default probability {life_s['lifetime_pd']:.0%} over the loans' life"
                ),
                life_s["lifetime_el_bps"] > 1.5 * life_ref["lifetime_el_bps"],
            ),
            (
                f"Outstanding in {horizon}",
                f"{c_fut['outstanding_share']:.0%}",
                (
                    ("Book held constant · " if constant_book else "Of today's loans · ")
                    + f"expected loss that year {c_fut['el_bps']:,.0f} bps"
                    if any_live
                    else "All loans repaid by then"
                ),
                False,
            ),
            (
                "[[physical|Physical]] Climate Cost",
                fmt_money(c_fut["physical_cost"], unit),
                f"A year in {horizon} · today {fmt_money(c_now['physical_cost'], unit)}"
                + (
                    f" ({c_fut['physical_cost'] / c_now['physical_cost']:.1f}×)"
                    if c_now["physical_cost"] > 0 and c_fut["physical_cost"] > 0
                    else ""
                ),
                False,
            ),
            (
                "[[transition|Transition]] Cost",
                fmt_money(c_fut["transition_cost"], unit),
                f"A year in {horizon}"
                + (
                    f", {c_fut['transition_cost'] / c_fut['physical_cost']:.1f}× the physical cost"
                    if c_fut["physical_cost"] > 0 and c_fut["transition_cost"] > 0
                    else ""
                )
                + f" · carbon {fmt_money(c_fut['carbon_cost'], unit)}"
                + (
                    f" · lost output {fmt_money(c_fut['output_loss'], unit)} · fossil plants at "
                    f"{c_fut['fossil_utilisation']:.0%} of today's output"
                    + (f", {int(c_fut['retired'])} retired" if c_fut["retired"] else "")
                    if volume_response
                    else f", after {c_fut['pass_through']:.0%} effective [[pass_through|pass-through]]"
                ),
                c_fut["transition_cost"] > c_fut["physical_cost"],
            ),
            (
                "[[return_period|1-in-100 Year]] Breaches",
                f"{int(c_fut['event_breaches'])}" if any_live else "–",
                (
                    f"Loans that could not pay in full ([[dscr|DSCR]] below 1×) in a 1-in-100 year flood year, of "
                    f"{int(c_fut['loans'])} outstanding in {horizon} · today {int(c_now['event_breaches'])}"
                    if any_live
                    else f"No loans outstanding in {horizon} · today {int(c_now['event_breaches'])}"
                )
                + (" · no insurance assumed" if ca_insured == 0 else f" · {ca_insured}% insured"),
                any_live and c_fut["event_breaches"] > c_now["event_breaches"],
            ),
        ]
    )

    nerd.block(["lifetime", "cost", "transition"], NERD, key="credit-tiles")

    k1, k2 = st.columns([5, 7], gap="small")
    with k1, st.container(border=True, key="panel-migration"):
        rating_note = theme.rich(
            "[[rating|Climate-adjusted ratings]] are [[dscr|DSCR]]-implied: each comes from the year's average "
            "DSCR after climate and transition costs, on the master scale below, not from a full agency rating."
        )
        if any_live:
            theme.panel_header("Climate-Adjusted Ratings", f"Today → {scen_word}")
            theme.migration_matrix(migration(credit, scenario, horizon, credit_excluded))
            st.markdown(
                f'<div class="note" style="margin-top:10px">Loans still outstanding in {horizon}. Grey: rating '
                f"unchanged. Red: downgraded. Green: upgraded. {rating_note}</div>",
                unsafe_allow_html=True,
            )
        else:
            theme.panel_header(
                "Climate-Adjusted Ratings", f"Today → Worst Before Repayment · {charts.SCENARIO_NAMES[scenario]}"
            )
            theme.migration_matrix(lifetime_migration(credit, life_loans, scenario, credit_excluded))
            st.markdown(
                f'<div class="note" style="margin-top:10px">Today\'s loans are all repaid by {repaid_by}, before '
                f"{horizon}, so this shows each loan's rating today against its worst rating in any year before "
                f"repayment ({trans_word}). Grey: never downgraded. Red: downgraded at some point. {rating_note}</div>",
                unsafe_allow_html=True,
            )
        with st.expander("Master Scale"):
            theme.ledger(
                ["Rating", "Average-Year DSCR", "One-Year PD", "Moody's Rating"],
                [
                    [
                        g,
                        "below 1.00×" if np.isinf(lo) else f"{lo:.2f}× and above",
                        f"{pd_ * 100:.2f}%",
                        MASTER_SCALE_SOURCE[g],
                    ]
                    for g, lo, pd_ in DSCR_SCALE
                ],
                numeric={2},
            )
            st.markdown(
                '<div class="note" style="margin-top:6px">PD: Moody\'s average one-year default rate for the '
                "matching rating, 1983–2006 (Corporate Default and Recovery Rates, 1920–2006, Exhibit 25). DSCR "
                "thresholds are a judgement. Recovery is calibrated to the 79.5% average ultimate recovery of "
                "project finance bank loans (Moody's, 1983–2018).</div>",
                unsafe_allow_html=True,
            )
        nerd.block(["pd", "migration"], NERD, key="migration")
    with k2, st.container(border=True, key="panel-el-time"):
        theme.panel_header(
            "Expected Credit Loss by Year",
            (f"Book held constant to {CONSTANT_BOOK_END}" if constant_book else "Today's loans as they run off")
            + f" · {trans_word}",
        )
        paths = (
            life_years[~life_years["asset_id"].isin(credit_excluded)]
            .groupby(["scenario", "year"], as_index=False)["el"]
            .sum()
        )
        fig = charts.annual_loss(paths, unit, TODAY_CLIMATE, height=300)
        st.plotly_chart(fig, width="stretch", config=PLOTLY_CONFIG)
        st.markdown(
            (
                '<div class="note">Each year: probability the loan defaults that year (having survived so far) × '
                "LGD × the full loan, refinanced at maturity instead of repaid. Balances do not fall, so changes over "
                "time come from climate, transition and earlier defaults, not repayment. "
                if constant_book
                else '<div class="note">Each year: probability the loan defaults that year (having survived so far) '
                "× LGD × the balance still owed. Balances fall as loans amortise, so losses fade as they are repaid. "
            )
            + "Dashed: today's physical climate and no transition.</div>",
            unsafe_allow_html=True,
        )
        nerd.block(["ead", "lifetime"], NERD, key="el-time")

    with st.container(border=True, key="panel-transition-sensitivity"):
        theme.panel_header(
            "Transition Sensitivity",
            ("Expected Loss to 2080" if constant_book else "Lifetime Expected Credit Loss")
            + f", bps · {charts.SCENARIO_NAMES[scenario]} Physical",
        )
        if unit != "USD":
            st.markdown(
                '<div class="note flagged-text" style="margin-bottom:8px">Carbon prices are in 2024 USD per '
                f"tonne; this portfolio is in {theme.esc(unit)}. Convert them before reading transition "
                "figures.</div>",
                unsafe_allow_html=True,
            )
        pass_levels = (0, 50, 75, 100)
        sens = transition_sensitivity(
            COMPUTE_KEY,
            result,
            credit_assumptions,
            carbon_model,
            scenario,
            tuple(sorted(credit_excluded)),
            pass_levels,
        )
        theme.heat_table(
            [TRANSITION_NAMES[k].replace("NGFS ", "") for k in TRANSITION_NAMES],
            [f"{pt}% Under Contracts" for pt in pass_levels],
            sens,
            fmt="{:,.0f}",
            scale="table",
        )
        st.markdown(
            '<div class="note" style="margin-top:8px">Rows: NGFS scenario. Columns: share of carbon cost '
            f"recovered on contracted sales, with open-market sales at {ca_pass_merchant}% and {ca_contracted}% of "
            "output under contracts (sidebar). Darker is worse. Lifetime loss depends on timing as well as severity: "
            "a shock that arrives after most of a loan is repaid costs less. "
            + (
                "Plants run less as their fuel's generation falls, so pass-through cannot protect them from "
                "lost output or retirement.</div>"
                if volume_response
                else "Plants keep today's output, so only the carbon cost counts.</div>"
            ),
            unsafe_allow_html=True,
        )
        nerd.block(["sensitivity", "ngfs_model", "transition"], NERD, key="transition-sensitivity")

    with st.container(border=True, key="panel-credit-loans"):
        theme.panel_header(
            "Loans Driving the Change",
            f"Largest increase in lifetime expected loss · {charts.SCENARIO_NAMES[scenario]} + {trans_word}",
        )
        ref_l = life_loans[life_loans["scenario"] == TODAY_CLIMATE].set_index("asset_id")
        cur_l = life_loans[life_loans["scenario"] == scenario].set_index("asset_id")
        cur_l = cur_l[~cur_l.index.isin(credit_excluded) & (cur_l["ead_today"] > 0)]
        grade_today = credit[credit["scenario"] == "baseline"].set_index("asset_id")["grade"]
        cur_l = cur_l.assign(
            d_el=cur_l["lifetime_el"] - ref_l["lifetime_el"].reindex(cur_l.index),
            grade_today=grade_today.reindex(cur_l.index),
        )
        cur_l = cur_l.assign(notch=notches(cur_l["grade_today"], cur_l["worst_grade"]))
        top = cur_l.sort_values("d_el", ascending=False).head(12)

        def ratio(x: float) -> str:
            if not np.isfinite(x):
                return "n/a"
            return "below 0×" if x < 0 else (">10×" if x > 10 else f"{x:.2f}×")

        theme.ledger(
            ["Asset", "Rating", "Lowest DSCR", "Default Prob.", "Lifetime EL", "Matures", "Δ EL"],
            [
                [
                    f'<span title="{theme.esc(names[a])}">{theme.esc(names[a])}</span>',
                    f"{r.grade_today} → {r.worst_grade}",
                    ratio(r.min_dscr),
                    f"{r.lifetime_pd:.0%}",
                    fmt_money(r.lifetime_el, unit),
                    f"{int(np.ceil(r.maturity))}",
                    fmt_money(r.d_el, unit),
                ]
                for a, r in top.iterrows()
            ],
            numeric={2, 3, 4, 5, 6},
            raw_html={0},
            flagged_rows={i for i, (_, r) in enumerate(top.iterrows()) if r.notch >= 2 or r.min_dscr < 1.0},
            tight=True,
        )
        st.markdown(
            '<div class="note" style="margin-top:8px">Over each loan\'s remaining life. Rating: today → the worst '
            "climate-adjusted rating before repayment. Lowest DSCR: the worst average year. Default Prob.: "
            "chance of default before the loan is repaid. Δ EL: lifetime expected loss above the same loan at "
            "today's climate. Red: downgraded two notches or more, or DSCR below 1.0× in some year.</div>",
            unsafe_allow_html=True,
        )
        nerd.block(["lifetime"], NERD, key="credit-loans")

    with st.container(border=True, key="panel-credit-basis"):
        theme.panel_header("Basis")
        sc = SCENARIOS[scenario]
        priced = credit[(credit["scenario"] == scenario) & (credit["horizon"] == horizon)]
        price_note = ", ".join(
            f"{region} {p:,.0f}" for region, p in priced.groupby("carbon_region")["carbon_price"].first().items()
        )
        price_note = f"{price_note} {PRICE_UNIT}" if priced["carbon_price"].gt(0).any() else ""
        used_model = next(iter(credit["ngfs_model"].dropna()), "–")
        basis = [
            f"Physical: {charts.SCENARIO_NAMES[scenario]} reaches {sc.warming_2100} by 2100 (IPCC AR6 best "
            f"estimate): {sc.ngfs}.",
            "Physical hazards in the numbers: riverine and coastal flood, tropical cyclone wind (damage), and flood, "
            "heat and drought downtime for power plants. Wildfire and hail are screening levels only.",
            f"Transition: {TRANSITION_NAMES[transition]}, NGFS Climate Scenarios Phase 5 (Nov 2024), "
            + (
                f"{used_model} model, the run with the median lifetime loss for this portfolio"
                if carbon_model == MEDIAN
                else f"{carbon_model} model"
            )
            + "."
            + (f" Carbon price in {horizon}: {price_note}." if price_note else ""),
            "Annual cost = expected damage (net of insurance) + downtime × earnings lost per day offline "
            f"+ transition cost: carbon after pass-through ({ca_pass}% on the {ca_contracted}% of output sold under "
            f"long-term contracts, {ca_pass_merchant}% on open-market sales)"
            + (
                ", plus margin lost as fossil plants follow their fuel's NGFS generation (capped at today's output; "
                + (
                    "plants close oldest first by commissioning year within their national fleet; plants with no "
                    "year follow the fleet average"
                    if output_response == "oldest_first"
                    else "every plant runs less by the same share"
                )
                + "; any plant that stops covering its fixed costs retires)."
                if volume_response
                else " (plants keep today's output)."
            ),
            f"Collateral haircut = annual cost capitalised over {ca_life} years at {ca_disc:.1f}%.",
            f"Loans without a loan_amount are sized to the lower of {ca_ltv:.0%} LTV and a {ca_sizing:.2f}× DSCR "
            f"({ca_tenor}-year tenor, {ca_rate:.1f}% interest).",
            (
                f"Constant book: loans are refinanced at maturity instead of repaid, so each stays at its full "
                f"amount to {CONSTANT_BOOK_END} unless it defaults; defaulted loans are not replaced. Each year's "
                "loss is survival × PD × LGD × the full loan, discounted at the loan rate."
                if constant_book
                else "Loans amortise with level payments from today (or loan_start_year). Horizon figures cover loans "
                "still outstanding then. Lifetime expected loss follows each loan year by year to repayment: costs "
                "interpolated between horizons (transition on the NGFS five-year grid), that year's PD and LGD on "
                "the balance owed, compounded for survival and discounted at the loan rate."
            ),
            "Plant downtime follows WRI's published curves for thermal power plants (Luo et al., 2023); cyclone "
            "damage follows Eberenz et al. (2021).",
            "Climate-adjusted ratings are DSCR-implied (the year's DSCR on the master scale), not agency ratings. The "
            "master scale is illustrative; replace it with your institution's own ratings and PDs.",
        ]
        if credit_excluded:
            basis.append(
                f"{len(credit_excluded)} assets flagged for review are excluded from totals (toggle in the sidebar)."
            )
        st.markdown(
            '<ul class="note" style="margin:0 0 0 18px">'
            + "".join(f"<li>{theme.esc(b)}</li>" for b in basis)
            + "</ul>",
            unsafe_allow_html=True,
        )
        nerd.block(["loan", "dscr", "lgd"], NERD, key="credit-basis")

# --------------------------------------------------------------------------- Assets

with tab_assets:
    c1, c2 = st.columns([1, 1])
    with c1, st.container(border=True, key="panel-conc"):
        theme.panel_header("Concentration", f"{metric_word}, {unit} Millions")
        st.plotly_chart(
            charts.concentration(sel_assets, money_unit=unit, metric_title=metric_word),
            width="stretch",
            config=PLOTLY_CONFIG,
        )
        st.markdown('<div class="note">Red: flagged for review.</div>', unsafe_allow_html=True)
        nerd.block(["concentration"], NERD, key="conc")
    with c2, st.container(border=True, key="panel-hazard-assets"):
        theme.panel_header("By Hazard, Top Assets", "% of Value")
        hz_assets = assets[
            (assets["metric"] == metric)
            & (assets["scenario"] == scenario)
            & (assets["horizon"] == horizon)
            & (assets["hazard"] != TOTAL)
        ].pivot_table(index="asset_id", columns="hazard", values="central_pct")
        order = sel_assets.sort_values("central", ascending=False)["asset_id"].head(15)
        theme.ledger(
            ["Asset", "Coastal", "Riverine", "Wind"],
            [
                [theme.esc(names[a])]
                + [f"{hz_assets.at[a, h]:.2f}%" if h in hz_assets else "–" for h in (COASTAL, RIVERINE, WIND)]
                for a in order
                if a in hz_assets.index
            ],
            numeric={1, 2, 3},
            raw_html={0},
        )
        nerd.block(["damage"], NERD, key="hazard-assets")
    st.markdown('<div class="panel-h" style="margin-top:18px"><span>All Assets</span></div>', unsafe_allow_html=True)
    table = sel_assets.merge(portfolio[["asset_id", "region", "country", "value"]], on="asset_id")
    table = table[
        [
            "asset_id",
            "name",
            "country",
            "value",
            "central",
            "central_pct",
            "low_pct",
            "high_pct",
            "combined_low_pct",
            "combined_high_pct",
            "flagged",
        ]
    ].sort_values("central", ascending=False)
    st.dataframe(
        table,
        hide_index=True,
        width="stretch",
        column_config={
            "asset_id": st.column_config.TextColumn("Asset ID"),
            "name": st.column_config.TextColumn("Name"),
            "country": st.column_config.TextColumn("Country"),
            "value": st.column_config.NumberColumn(f"Value ({unit})", format="%.0f"),
            "central": st.column_config.NumberColumn(f"Loss ({unit})", format="%.0f"),
            "central_pct": st.column_config.NumberColumn("Loss (% of Value)", format="%.2f"),
            "low_pct": st.column_config.NumberColumn("Climate Low (%)", format="%.2f"),
            "high_pct": st.column_config.NumberColumn("Climate High (%)", format="%.2f"),
            "combined_low_pct": st.column_config.NumberColumn("All-Source Low (%)", format="%.2f"),
            "combined_high_pct": st.column_config.NumberColumn("All-Source High (%)", format="%.2f"),
            "flagged": st.column_config.CheckboxColumn("Flagged"),
        },
    )
    st.download_button(
        "Download All Results (CSV)",
        result.assets.merge(portfolio[["asset_id", "name", "country"]], on="asset_id").to_csv(index=False),
        "stress_test_results.csv",
    )

# --------------------------------------------------------------------------- Asset detail

with tab_detail:
    default = sel_assets.sort_values("central", ascending=False)["asset_id"].iloc[0]
    asset_id = st.selectbox(
        "Asset",
        list(portfolio["asset_id"]),
        index=list(portfolio["asset_id"]).index(default),
        format_func=lambda a: f"{names[a]} ({a})",
    )
    row = portfolio.set_index("asset_id").loc[asset_id]
    q = qmatrix.set_index("asset_id").loc[asset_id]
    is_flagged = asset_id in flagged_ids
    a_all = assets[(assets["asset_id"] == asset_id) & (assets["hazard"] == TOTAL)].set_index(
        ["scenario", "horizon", "metric"]
    )

    def asset_pct(scen: str, hor: str, met: str) -> float:
        key = (scen, hor, met)
        return float(a_all.at[key, "central_pct"]) if key in a_all.index else float("nan")

    with st.container(border=True, key="panel-asset-head"):
        theme.panel_header(row["name"], f"{row['country'] or row['region']} · {row['asset_type'].title()}")
        status_chip = (
            '<span class="flagged-text" style="font-weight:600;align-self:center">Flagged for Review</span>'
            if is_flagged
            else theme.chip("ok", "Within Normal Range")
        )
        facts = [
            ("Value", fmt_money(row["value"], unit)),
            ("Floor Height", f"{row['elevation_m']:.1f} m"),
            ("Damageable Share", f"{row['structure_share']:.0%}"),
        ]
        st.markdown(
            '<div style="display:flex;gap:10px;flex-wrap:wrap;margin:0 0 14px 0">'
            + status_chip
            + "".join(theme.chip("info", f"{k}: {v}") for k, v in facts)
            + "</div>",
            unsafe_allow_html=True,
        )
        exp = quality.explain(result, asset_id, scenario, horizon)
        prot_now = result.protection.set_index(["asset_id", "hazard"])
        d_sel = result.depths[
            (result.depths["asset_id"] == asset_id)
            & (result.depths["scenario"] == scenario)
            & (result.depths["horizon"] == horizon)
        ]
        dominant = (
            assets[
                (assets["asset_id"] == asset_id)
                & (assets["metric"] == "eal")
                & (assets["scenario"] == scenario)
                & (assets["horizon"] == horizon)
                & (assets["hazard"] != TOTAL)
            ]
            .sort_values("central", ascending=False)["hazard"]
            .iloc[0]
        )
        if dominant == WIND:
            # Wind has no defence model: show the 1-in-100 storm instead.
            w100 = assets[
                (assets["asset_id"] == asset_id)
                & (assets["hazard"] == WIND)
                & (assets["metric"] == "loss_rp100")
                & (assets["scenario"] == scenario)
                & (assets["horizon"] == horizon)
            ]["central_pct"]
            defence_tile = (
                "1-in-100 Year Storm",
                f"{(w100.iloc[0] if len(w100) else 0):.0f}% damage",
                "Cyclone wind: share of value, no defence model",
                False,
            )
        else:
            design = prot_now.at[(asset_id, dominant), "protection_rp"]
            eff = d_sel.loc[d_sel["hazard"] == dominant, "protection_rp"].median()
            defence_tile = (
                "Defences Hold To (Years)",
                "None" if np.isnan(design) else f"1-in-{design:,.0f} → {eff:,.0f}",
                f"{HAZARD_NAMES[dominant]}: design → {horizon} (model median)",
                False,
            )
        theme.tiles(
            [
                ("Annual Loss Today", f"{asset_pct('baseline', 'baseline', 'eal'):.2f}%", "% of value per year", False),
                (
                    f"Annual Loss {charts.SCENARIO_NAMES[scenario]} {horizon}",
                    f"{asset_pct(scenario, horizon, 'eal'):.2f}%",
                    "% of value per year",
                    asset_pct(scenario, horizon, "eal") > 5,
                ),
                (
                    "1-in-100 Year Loss",
                    f"{asset_pct(scenario, horizon, 'loss_rp100'):.1f}%",
                    f"% of value, {charts.SCENARIO_NAMES[scenario]} {horizon}",
                    False,
                ),
                defence_tile,
            ]
        )
        title = "Why This Asset Is Flagged" if is_flagged else exp["headline"]
        theme.callout(title, exp["points"], exp["actions"] if is_flagged else [], calm=not is_flagged)
        nerd.block(["eal", "event"], NERD, key="asset-head")

    c1, c2 = st.columns([7, 5], gap="small")
    with c1, st.container(border=True, key="panel-asset-heat"):
        theme.panel_header("Loss by Horizon", f"% of value · {charts.SCENARIO_NAMES[scenario]}")
        horizons = HORIZONS
        theme.heat_table(
            [METRIC_TITLES[m] for m in ("eal", "loss_rp100", "loss_rp250")],
            ["Today", *horizons],
            [
                [asset_pct("baseline", "baseline", m), *[asset_pct(scenario, h, m) for h in horizons]]
                for m in ("eal", "loss_rp100", "loss_rp250")
            ],
        )
        st.markdown(
            '<div class="note" style="margin-top:8px">Shading compares horizons within each row: darker is larger. '
            "Event-loss rows show the damage from a single flood of that rarity.</div>",
            unsafe_allow_html=True,
        )
        nerd.block(["eal", "uncertainty"], NERD, key="asset-heat")
    with c2, st.container(border=True, key="panel-asset-checks"):
        theme.panel_header("Checks")
        theme.ledger(
            ["Check", "Result"],
            [
                [theme.esc(title), theme.chip(q[f"{key}_status"], q[f"{key}_label"])]
                for key, (title, _) in quality.CHECKS.items()
            ],
            numeric={1},
            raw_html={0, 1},
        )
        nerd.block(["flags"], NERD, key="asset-checks")

    with st.container(border=True, key="panel-asset-credit"):
        theme.panel_header("Credit", f"{charts.SCENARIO_NAMES[scenario]} {horizon} · {TRANSITION_NAMES[transition]}")
        ac = credit[credit["asset_id"] == asset_id].set_index(["scenario", "horizon"])
        if (scenario, horizon) in ac.index and ("baseline", "baseline") in ac.index:
            today_c, fut_a = ac.loc[("baseline", "baseline")], ac.loc[(scenario, horizon)]

            def ratio_txt(x: float) -> str:
                if not np.isfinite(x):
                    return "n/a"
                return "below 0×" if x < 0 else (">10×" if x > 10 else f"{x:.2f}×")

            al = life_loans[life_loans["asset_id"] == asset_id].set_index("scenario")
            a_life, a_ref = al.loc[scenario], al.loc[TODAY_CLIMATE]
            live_a = bool(fut_a["outstanding"])
            loan_today = today_c["ead"]
            theme.tiles(
                [
                    (
                        "Lifetime Expected Loss",
                        fmt_money(a_life["lifetime_el"], unit),
                        (
                            f"{a_life['lifetime_el'] / loan_today * 1e4:,.0f} bps of the loan · default "
                            f"probability {a_life['lifetime_pd']:.0%} · today's climate "
                            f"{fmt_money(a_ref['lifetime_el'], unit)}"
                            if loan_today > 0
                            else "No loan outstanding"
                        ),
                        a_life["lifetime_el"] > 1.5 * a_ref["lifetime_el"],
                    ),
                    (
                        "Climate-Adjusted Rating",
                        f"{today_c['grade']} → {a_life['worst_grade']}",
                        f"Today → worst before repayment · lowest DSCR {ratio_txt(a_life['min_dscr'])} · repaid "
                        f"{int(np.ceil(a_life['maturity']))}",
                        a_life["worst_grade"] != today_c["grade"],
                    ),
                    (
                        f"DSCR 1-in-100 Year, {horizon}",
                        ratio_txt(fut_a["dscr_event"]) if live_a else "Repaid",
                        f"Today {ratio_txt(today_c['dscr_event'])}"
                        + (f" · average year {ratio_txt(fut_a['dscr'])}" if live_a else ""),
                        live_a and fut_a["dscr_event"] < 1.0,
                    ),
                    (
                        f"LTV After Haircut, {horizon}",
                        ("∞" if not np.isfinite(fut_a["ltv"]) else f"{fut_a['ltv']:.0%}") if live_a else "Repaid",
                        f"Haircut {fut_a['haircut_pct']:.1f}% of value",
                        live_a and fut_a["ltv"] > 0.8,
                    ),
                    (
                        "Downtime",
                        f"{fut_a['downtime_days']:.1f} d/yr",
                        f"Flood {fut_a['flood_downtime_days']:.1f} · heat and drought {fut_a['chronic_days']:.1f}",
                        False,
                    ),
                    (
                        "Transition Cost",
                        fmt_money(fut_a["transition_cost"], unit),
                        f"A year · carbon {fmt_money(fut_a['carbon_cost'], unit)} on "
                        f"{fut_a['emissions_t'] * fut_a['utilisation'] / 1e6:.2f} MtCO2"
                        + (
                            (" · retired" if fut_a["retired"] else f" · output {fut_a['utilisation']:.0%} of today")
                            if volume_response and pd.notna(fut_a["fuel"])
                            else ""
                        ),
                        False,
                    ),
                ]
            )
        else:
            st.markdown('<div class="note">No credit result for this asset.</div>', unsafe_allow_html=True)
        nerd.block(["dscr", "lgd"], NERD, key="asset-credit")

    cols = st.columns(2, gap="small")
    for col, hazard in zip(cols, [RIVERINE, COASTAL]):
        with col, st.container(border=True, key=f"panel-depth-{hazard}"):
            d = result.depths[(result.depths["asset_id"] == asset_id) & (result.depths["hazard"] == hazard)]
            design_rp = (
                prot_now.loc[(asset_id, hazard), "protection_rp"] if (asset_id, hazard) in prot_now.index else np.nan
            )
            design_depth = None
            if not np.isnan(design_rp) and design_rp <= RETURN_PERIODS[-1] and len(d):
                anchor = (
                    d[d["scenario"] == "baseline"]
                    if hazard == COASTAL
                    else d[(d["scenario"] == scenario) & (d["horizon"] == HORIZONS[0])]
                )
                if len(anchor):
                    curve = np.median(np.clip(anchor[list(RETURN_PERIODS)].to_numpy(dtype=float), 0, None), axis=0)
                    design_depth = float(np.interp(np.log(design_rp), np.log(RETURN_PERIODS), curve)) or None
            theme.panel_header(
                f"{HAZARD_NAMES[hazard]} Depth",
                "No Defences" if np.isnan(design_rp) else f"Designed For 1-in-{design_rp:,.0f}",
            )
            depths_here = d[list(RETURN_PERIODS)].to_numpy(dtype=float)
            if not np.nan_to_num(np.clip(depths_here, 0, None)).any():
                st.markdown(
                    f'<div class="note" style="padding:40px 0;text-align:center;font-size:14px">No '
                    f"{HAZARD_NAMES[hazard].lower()} at this location, today or in any scenario.</div>",
                    unsafe_allow_html=True,
                )
            else:
                st.plotly_chart(
                    charts.depth_curves(d, RETURN_PERIODS, scenario, horizon, float(row["elevation_m"]), design_depth),
                    width="stretch",
                    config=PLOTLY_CONFIG,
                )
                st.markdown(
                    '<div class="note">Where the scenario line crosses the design depth is the new, more frequent '
                    "flood the defence can no longer hold back.</div>",
                    unsafe_allow_html=True,
                )
            nerd.block(["defences", "damage"], NERD, key=f"depth-{hazard}")

    if result.heat is not None:
        h = result.heat.assets[result.heat.assets["asset_id"] == asset_id].set_index(["scenario", "horizon", "metric"])
        if len(h):
            with st.container(border=True, key="panel-asset-heatstress"):
                theme.panel_header("Heat", charts.SCENARIO_NAMES[scenario])

                def hv(scen: str, hor: str, met: str, fmt: str) -> str:
                    return fmt.format(h.at[(scen, hor, met), "central"]) if (scen, hor, met) in h.index else "n/a"

                theme.tiles(
                    [
                        (
                            "Work Hours Lost Today",
                            hv("baseline", "baseline", "work_loss_pct", "{:.1f}%"),
                            "Un-cooled conditions",
                            False,
                        ),
                        (
                            f"Change by {WORK_LOSS_LAST}",
                            hv(scenario, WORK_LOSS_LAST, "work_loss_change_pp", "{:+.1f} pp"),
                            "Model median",
                            False,
                        ),
                        (
                            f"Cooling Demand {horizon}",
                            hv(scenario, horizon, "cdd_change_pct", "{:+.0f}%"),
                            "Change in degree days",
                            False,
                        ),
                    ]
                )
                nerd.block(["downtime", "heat"], NERD, key="asset-heatstress")

# --------------------------------------------------------------------------- Heat

with tab_heat:
    if result.heat is None or result.heat.totals.empty:
        st.markdown('<div class="note">No heat results for this portfolio.</div>', unsafe_allow_html=True)
    else:
        ht = result.heat.totals
        hti = ht.set_index(["scenario", "horizon", "metric"])

        def heat_total(scen: str, hor: str, met: str, fmt: str) -> str:
            key = (scen, hor, met)
            return fmt.format(hti.at[key, "central"]) if key in hti.index else "n/a"

        cdd_last = max(h for s_, h, m_ in hti.index if s_ == scenario and m_ == "cdd_change_pct")
        theme.tiles(
            [
                (
                    "Work Hours Lost Today",
                    heat_total("baseline", "baseline", "work_loss_pct", "{:.1f}%"),
                    "Value-weighted, un-cooled conditions",
                    False,
                ),
                (
                    f"Work Hours Lost, Change to {WORK_LOSS_LAST}",
                    heat_total(scenario, WORK_LOSS_LAST, "work_loss_change_pp", "{:+.1f} pp"),
                    f"{charts.SCENARIO_NAMES[scenario]}, model median",
                    False,
                ),
                (
                    f"Cooling Demand, Change to {cdd_last}",
                    heat_total(scenario, cdd_last, "cdd_change_pct", "{:+.0f}%"),
                    f"{charts.SCENARIO_NAMES[scenario]}, degree days above 18 °C",
                    False,
                ),
            ]
        )
        c1, c2 = st.columns(2, gap="small")
        panels = (
            (
                c1,
                "work_loss_change_pp",
                "Work Hours Lost to Heat Stress",
                "Change vs. Today (pp)",
                " pp",
                "panel-heat-wl",
            ),
            (c2, "cdd_change_pct", "Cooling Demand", "Change vs. Today (%)", "%", "panel-heat-cdd"),
        )
        for col, metric_name, title, axis_title, unit_suffix, key in panels:
            with col, st.container(border=True, key=key):
                theme.panel_header(title, "Change vs. Today, Model Range Shaded")
                t = ht[ht["metric"] == metric_name].rename(
                    columns={"central": "central_pct", "low": "low_pct", "high": "high_pct"}
                )
                t = t.assign(combined_low_pct=t["low_pct"], combined_high_pct=t["high_pct"])
                base_row = pd.DataFrame(
                    [
                        dict.fromkeys(
                            ["central_pct", "low_pct", "high_pct", "combined_low_pct", "combined_high_pct"], 0.0
                        )
                        | {"scenario": "baseline", "horizon": "baseline"}
                    ]
                )
                fig = charts.trajectory(pd.concat([base_row, t], ignore_index=True), band="climate", unit=unit_suffix)
                fig.update_yaxes(title_text=axis_title)
                st.plotly_chart(fig, width="stretch", config=PLOTLY_CONFIG)
                with st.expander("Table View"):
                    st.dataframe(
                        t[["scenario", "horizon", "low_pct", "central_pct", "high_pct"]]
                        .rename(
                            columns={
                                "scenario": "Scenario",
                                "horizon": "Horizon",
                                "low_pct": "Low",
                                "central_pct": "Central",
                                "high_pct": "High",
                            }
                        )
                        .round(2),
                        hide_index=True,
                        width="stretch",
                    )
                nerd.block(["heat"], NERD, key=f"{key}")
        money = ht[ht["metric"].isin(["labour_cost_increase", "cooling_cost_increase"])]
        with st.container(border=True, key="panel-heat-notes"):
            theme.panel_header("Reading These Numbers")
            notes = [
                "Heat does not damage assets the way floods do; it raises operating costs.",
                "Each change is measured against the same climate model's own historical run, so model bias "
                "cancels out.",
                "Work hours lost assumes outdoor or un-cooled conditions, so it overstates losses at "
                "air-conditioned sites.",
                f"Work-loss data runs to {WORK_LOSS_LAST}; cooling demand runs to {cdd_last}.",
            ]
            if not len(money):
                notes.append(
                    "Add annual_labour_cost or annual_cooling_cost columns to the portfolio to see these in money."
                )
            st.markdown(
                '<ul class="note" style="margin:0 0 0 18px">'
                + "".join(f"<li>{theme.esc(n)}</li>" for n in notes)
                + "</ul>",
                unsafe_allow_html=True,
            )
            if len(money):
                theme.ledger(
                    ["Scenario", "Horizon", "Cost", "Central", "Range"],
                    [
                        [
                            charts.SCENARIO_NAMES.get(r.scenario, r.scenario),
                            r.horizon,
                            "Labour" if r.metric.startswith("labour") else "Cooling",
                            fmt_money(r.central, unit),
                            f"{fmt_money(r.low, unit)} – {fmt_money(r.high, unit)}",
                        ]
                        for r in money.itertuples()
                    ],
                    numeric={3, 4},
                )
            nerd.block(["heat", "downtime"], NERD, key="heat-notes")

# --------------------------------------------------------------------------- Review & data quality

with tab_review:
    n_assets = len(qmatrix)
    n_flagged = result.review["asset_id"].nunique()
    n_gaps = int((qmatrix["coverage_status"] != "ok").sum())
    n_spread = int((qmatrix["spread_status"] == "warning").sum())
    n_default = int((qmatrix["defences_status"] != "ok").sum())
    n_clean = int((qmatrix["issues"] == 0).sum())
    theme.tiles(
        [
            (
                "Flagged for Review",
                f"{n_flagged}",
                f"Loss above {REVIEW_EAL_PCT:g}% a year, or chronic flooding",
                n_flagged > 0,
            ),
            ("Models Disagree", f"{n_spread}", "Climate range over 2× the central estimate", False),
            ("Flood Data Gaps", f"{n_gaps}", "Asset sits on a water cell for a hazard", False),
            (
                "Defence Data",
                f"{n_default / n_assets:.0%} Default" if n_assets else "n/a",
                "Assets without site-specific defences",
                n_assets > 0 and n_default / n_assets > 0.5,
            ),
            ("Pass All Checks", f"{n_clean} / {n_assets}", "No critical or review items", False),
        ]
    )

    with st.container(border=True, key="panel-matrix"):
        theme.panel_header("Check Matrix", "Assets with at least one issue, most severe first")
        st.markdown(
            '<div class="legend-row">'
            + "".join(theme.chip(s) for s in ("critical", "warning", "info", "ok"))
            + '<span class="note" style="align-self:center">Hover a column title or cell for detail.</span></div>',
            unsafe_allow_html=True,
        )
        columns = [(key, title) for key, (title, _) in quality.CHECKS.items()]
        issues = qmatrix[qmatrix["issues"] > 0]
        cap = 25
        if len(issues):
            theme.matrix(columns, issues.head(cap).to_dict("records"), flagged_ids)
            if len(issues) > cap:
                st.markdown(
                    f'<div class="note">+ {len(issues) - cap} more assets with issues.</div>', unsafe_allow_html=True
                )
        else:
            st.markdown(f'<div class="note">All {n_assets} assets pass every check.</div>', unsafe_allow_html=True)
        st.markdown(
            f'<div class="note" style="margin-top:10px">{n_clean} other assets pass all checks.</div>',
            unsafe_allow_html=True,
        )
        with st.expander("What Each Check Means"):
            theme.ledger(["Check", "What It Tests"], [[t, d] for t, d in quality.CHECKS.values()], numeric=set())
        with st.expander("Show All Assets"):
            theme.matrix(columns, qmatrix.to_dict("records"), flagged_ids)
        nerd.block(["flags"], NERD, key="matrix")

    c1, c2 = st.columns([1, 1], gap="small")
    with c1, st.container(border=True, key="panel-defences"):
        theme.panel_header("Flood Defences Used", "Number of assets")
        bins = [
            (0, 10, "Up to 1-in-10"),
            (10, 50, "1-in-10 to 1-in-50"),
            (50, 100, "1-in-50 to 1-in-100"),
            (100, 500, "1-in-100 to 1-in-500"),
            (500, np.inf, "Above 1-in-500"),
        ]
        pr = result.protection
        rows, counts = [], {}
        for hazard in (RIVERINE, COASTAL):
            vals = pr.loc[pr["hazard"] == hazard, "protection_rp"].to_numpy(dtype=float)
            counts[hazard] = [int(np.sum(np.isnan(vals)))] + [
                int(np.sum((vals > lo) & (vals <= hi))) for lo, hi, _ in bins
            ]
        top = max(max(c) for c in counts.values()) or 1
        for i, label in enumerate(["None Assumed", *[b[2] for b in bins]]):
            cells = [
                f'<div class="bar-cell"><div class="bar" style="width:{counts[h][i] / top * 65:.1f}%;'
                f'background:{theme.HAZARD_COLOURS[h]}"></div>{counts[h][i]}</div>'
                for h in (RIVERINE, COASTAL)
            ]
            rows.append([label, *cells])
        theme.ledger(["Standard", "Riverine", "Coastal"], rows, numeric=set(), raw_html={1, 2})
        st.markdown(
            '<div class="note" style="margin-top:8px">If every asset lands in one row, the default is a single '
            "national value rather than site data. Supplying real defence standards is the biggest single "
            "improvement to the result.</div>",
            unsafe_allow_html=True,
        )
        nerd.block(["defences"], NERD, key="defences")
    with c2, st.container(border=True, key="panel-flag-reasons"):
        theme.panel_header("Flagged Assets", "Highest annual loss in any scenario")
        flagged = qmatrix[qmatrix["asset_id"].isin(flagged_ids)].sort_values("worst_pct", ascending=False)
        if len(flagged):
            top_pct = flagged["worst_pct"].max() or 1
            theme.ledger(
                ["Asset", "Annual Loss (Max)", "Main Reason"],
                [
                    [
                        theme.esc(r.name),
                        f'<div class="bar-cell"><div class="bar" style="width:{r.worst_pct / top_pct * 55:.1f}%;'
                        f'background:{theme.CRITICAL}"></div>{r.worst_pct:.1f}%</div>',
                        "Chronic flooding" if r.chronic_status == "critical" else "Loss above threshold",
                    ]
                    for r in flagged.itertuples()
                ],
                numeric=set(),
                raw_html={0, 1},
                flagged_rows=set(range(len(flagged))),
            )
            st.markdown(
                '<div class="note" style="margin-top:8px">Open an asset in the Asset Detail tab for a plain-'
                "English explanation and the data that would firm it up.</div>",
                unsafe_allow_html=True,
            )
        else:
            st.markdown('<div class="note">No assets flagged.</div>', unsafe_allow_html=True)
        nerd.block(["flags"], NERD, key="flag-reasons")

    with st.expander("Audit Detail (Raw Messages)"):
        st.dataframe(result.review.rename(columns=str.title), hide_index=True, width="stretch")
        st.dataframe(pd.DataFrame({"Warning": result.warnings}), hide_index=True, width="stretch")

# --------------------------------------------------------------------------- Method

with tab_method:
    method = (ROOT / "docs" / "methodology.md").read_text().split("\n\n", 2)[2]  # skip title and intro
    limits = (ROOT / "README.md").read_text().split("## Limitations", 1)[1].split("\n## ", 1)[0]
    image = re.compile(r"^\s*!\[[^\]]*\]\([^)]*\)\s*$", re.M)  # repo-relative images do not resolve here
    # Links to files in the repo point at GitHub, since the app cannot serve them.
    method = re.sub(r"\]\(\.\./([^)]+)\)", rf"]({REPO_BLOB}/\1)", image.sub("", method))
    limits = re.sub(r"\]\((?!https?:|#)([^)]+)\)", rf"]({REPO_BLOB}/\1)", limits)
    st.markdown(method)
    st.markdown("## Limitations" + limits)

# --------------------------------------------------------------------------- footer

theme.footer(
    [
        ("Portfolio", f"{choice} · {len(portfolio)} assets · {fmt_money(total_value, unit)}"),
        ("Coverage", coverage_text(portfolio)),
        (
            "Data Sources",
            "WRI Aqueduct Floods · FLOPROS · JRC damage curves · IRIS cyclones · OS-Climate heat and drought · "
            "NGFS Phase 5 · WRI power plant database · Moody's default and recovery rates · CERC",
        ),
        (
            "Basis",
            f"{PROTECTION_TITLES[protection]} · "
            + ("defence heights held fixed" if dynamic else "defence return periods held fixed")
            + " · screening-grade, ~1 km flood resolution",
        ),
    ]
)
