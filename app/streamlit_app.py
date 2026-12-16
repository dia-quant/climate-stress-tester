"""Climate Portfolio Stress Tester - dashboard.

streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import charts  # noqa: E402
import theme  # noqa: E402

from stresstest import PointCache, PortfolioError, run, validate  # noqa: E402
from stresstest.config import DATA_DIR, DEFAULT_CACHE_PATH  # noqa: E402
from stresstest.engine import METRIC_LABELS, TOTAL  # noqa: E402
from stresstest.hazards.flood import COASTAL, RETURN_PERIODS, RIVERINE  # noqa: E402
from stresstest.protection import PROTECTION_MODES  # noqa: E402

st.set_page_config(page_title="Climate Portfolio Stress Tester", page_icon="🌊", layout="wide")
theme.inject()

PORTFOLIOS = {
    "India thermal power fleet (168 real plants)": DATA_DIR / "portfolios" / "india_thermal_fleet.csv",
    "Global sample (16 fictional assets)": DATA_DIR / "sample_portfolio.csv",
}
PLOTLY_CONFIG = {"displayModeBar": False}
# World outlines served from app/static (Streamlit static serving), not from cdn.plot.ly.
MAP_CONFIG = {**PLOTLY_CONFIG, "topojsonURL": "app/static/topojson/"}
HAZARD_NAMES = {RIVERINE: "Riverine flood", COASTAL: "Coastal flood", TOTAL: "Flood (total)"}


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
):
    portfolio = validate(pd.read_csv(io.BytesIO(csv_bytes)), default_structure_share=structure_share)
    if defence_override:
        portfolio["flood_protection_rp"] = defence_override
    if raise_ids and raise_m:
        sel = portfolio["asset_id"].isin(raise_ids)
        portfolio.loc[sel, "elevation_m"] = portfolio.loc[sel, "elevation_m"] + raise_m
    return run(portfolio, PointCache(DEFAULT_CACHE_PATH), protection=protection, dynamic_protection=dynamic)


def fmt_money(v: float, unit: str) -> str:
    prefix = f"{unit} " if unit else ""
    for div, suffix in ((1e9, "bn"), (1e6, "M"), (1e3, "k")):
        if abs(v) >= div:
            return f"{prefix}{v / div:,.{0 if abs(v) / div >= 100 else 1}f}{suffix}"
    return f"{prefix}{v:,.0f}"


# --------------------------------------------------------------------------- sidebar: portfolio & assumptions

with st.sidebar:
    st.header("Portfolio")
    choice = st.radio("Portfolio", [*PORTFOLIOS, "Upload a CSV"], label_visibility="collapsed")
    if choice == "Upload a CSV":
        upload = st.file_uploader("CSV with asset_id, lat, lon, value, asset_type", type="csv")
        st.caption(
            "Optional columns: name, structure_share, elevation_m, flood_protection_rp, work_intensity, "
            "annual_labour_cost, annual_cooling_cost. New locations are fetched from the open hazard "
            "store (about 10–20 s) and cached."
        )
        if upload is None:
            st.info("Upload a portfolio to start, or pick one of the included portfolios.")
            st.stop()
        csv_bytes = upload.getvalue()
    else:
        csv_bytes = PORTFOLIOS[choice].read_bytes()
    unit = st.text_input("Currency of `value`", value="USD", max_chars=8)

    st.header("Assumptions")
    protection = st.selectbox(
        "Default flood defences",
        list(PROTECTION_MODES),
        format_func=PROTECTION_MODES.get,
        help="Applies where the portfolio gives no flood_protection_rp.",
    )
    dynamic = st.toggle(
        "Defences keep their height as floods worsen",
        value=True,
        help="On: a defence built for today's 100-year flood protects against a less rare event in "
        "a wetter future. Off: it keeps its return period (understates climate change).",
    )
    structure_share = st.slider(
        "Damageable share of value (where blank)",
        0.1,
        1.0,
        1.0,
        0.05,
        help="Floods damage structures and contents, not land.",
    )

    st.header("What-if")
    preview = validate(pd.read_csv(io.BytesIO(csv_bytes)))
    override_on = st.checkbox("Set one defence standard for every asset")
    defence_override = (
        float(st.select_slider("Defence standard (years)", [10, 25, 50, 100, 250, 500, 1000], value=100))
        if override_on
        else None
    )
    raise_ids = tuple(
        st.multiselect(
            "Raise these assets", preview["asset_id"], format_func=lambda a: preview.set_index("asset_id").at[a, "name"]
        )
    )
    raise_m = st.slider("…by (m)", 0.0, 3.0, 1.0, 0.25) if raise_ids else 0.0

try:
    with st.spinner("Running the stress test…"):
        result = compute(csv_bytes, protection, dynamic, structure_share, defence_override, raise_ids, raise_m)
        whatif_active = bool(defence_override or (raise_ids and raise_m))
        reference = compute(csv_bytes, protection, dynamic, structure_share, None, (), 0.0) if whatif_active else None
except PortfolioError as err:
    st.error(f"Portfolio problem: {err}")
    st.stop()

portfolio = result.portfolio
total_value = float(portfolio["value"].sum())
names = portfolio.set_index("asset_id")["name"]

# --------------------------------------------------------------------------- masthead & filter row

masthead_slot = st.empty()
f1, f2, f3 = st.columns([1, 1, 2])
scenario = f1.selectbox("Scenario", ["ssp585", "ssp245"], format_func=charts.SCENARIO_NAMES.get)
horizon = f2.selectbox("Horizon", ["2080", "2050", "2030"])
metric = f3.radio("Flood metric", ["eal", "loss_rp100", "loss_rp250"], format_func=METRIC_LABELS.get, horizontal=True)
is_eal = metric == "eal"

with masthead_slot.container():
    theme.masthead(f"Physical climate risk : {charts.SCENARIO_NAMES[scenario]} · {horizon}")
st.markdown(
    f'<div class="subline">{theme.esc(choice)} · {len(portfolio)} assets · total value '
    f"{theme.esc(fmt_money(total_value, unit))} · open data: WRI Aqueduct floods, FLOPROS defences, "
    "JRC damage curves, CMIP6 heat indicators</div>",
    unsafe_allow_html=True,
)

totals = result.totals
flood_totals = totals[(totals["hazard"] == TOTAL) & (totals["metric"] == metric)]
sel_total = flood_totals[(flood_totals["scenario"] == scenario) & (flood_totals["horizon"] == horizon)].iloc[0]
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
metric_word = METRIC_LABELS[metric]

whatif_note = None
if reference is not None:
    ref = reference.totals
    ref_row = ref[
        (ref["hazard"] == TOTAL)
        & (ref["metric"] == metric)
        & (ref["scenario"] == scenario)
        & (ref["horizon"] == horizon)
    ].iloc[0]
    whatif_note = f"what-if: {fmt_money(sel_total.central - ref_row.central, unit)} vs. no what-if"

tabs = st.tabs(["Dashboard", "Assets", "Asset detail", "Heat", "Review & data quality", "Method"])

# --------------------------------------------------------------------------- Dashboard

with tabs[0]:
    row1_left, row1_right = st.columns([5, 7], gap="small")
    with row1_left, st.container(border=True, key="panel-glance"):
        theme.panel_header("Numbers at a glance", metric_word)
        change_pp = sel_total.central_pct - base_total.central_pct
        theme.kpi_rows(
            [
                (
                    f"{'Annual' if is_eal else 'Event'} loss ({unit})",
                    "loss",
                    fmt_money(sel_total.central, ""),
                    whatif_note or ("per year, central estimate" if is_eal else "sum over assets: upper bound"),
                ),
                ("Share of value", "pct", f"{sel_total.central_pct:.2f}%", f"{change_pp:+.2f} pp vs. today"),
                (
                    "Range, all sources",
                    "range",
                    f"{sel_total.combined_low_pct:.2f}–{sel_total.combined_high_pct:.2f}%",
                    None,
                ),
                ("Assets with loss", "pin", f"{len(exposed)} / {len(portfolio)}", f"top 10 carry {top10_share:.0f}%"),
                ("Flagged for review", "flag", f"{result.review['asset_id'].nunique()}", None),
            ]
        )

    with row1_right, st.container(border=True, key="panel-breakdown"):
        theme.panel_header("Loss breakdown", f"{charts.SCENARIO_NAMES[scenario]} · {horizon}")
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
            st.markdown('<div class="note"><b>By hazard</b></div>', unsafe_allow_html=True)
            theme.segmented_bar(
                [
                    (
                        HAZARD_NAMES[h],
                        (now.at[h, "central"] / total_central) if total_central else 0,
                        theme.HAZARD_COLOURS[h],
                    )
                    for h in (COASTAL, RIVERINE)
                    if h in now.index
                ]
            )
            theme.ledger(
                ["Hazard", "% of loss", "Today", horizon],
                [
                    [
                        theme.swatch(theme.HAZARD_COLOURS[h]) + theme.esc(HAZARD_NAMES[h]),
                        f"{(now.at[h, 'central'] / total_central * 100) if total_central else 0:.0f}%",
                        f"{today.at[h, 'central_pct']:.3f}%",
                        f"{now.at[h, 'central_pct']:.3f}%",
                    ]
                    for h in (COASTAL, RIVERINE)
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
                '<div class="note" style="margin-top:14px"><b>Where the uncertainty comes from</b></div>',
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

    row2_left, row2_right = st.columns([8, 4], gap="small")
    with row2_left, st.container(border=True, key="panel-map"):
        theme.panel_header("Asset locations", f"shade: {metric_word.lower()}")
        m = sel_assets.merge(portfolio[["asset_id", "lat", "lon", "value"]], on="asset_id")
        st.plotly_chart(charts.asset_map(m, metric_word.lower()), width="stretch", config=MAP_CONFIG)
        st.markdown(charts.map_legend_html(metric_word), unsafe_allow_html=True)
    with row2_right, st.container(border=True, key="panel-ledger"):
        theme.panel_header("Most exposed assets")
        top = sel_assets.sort_values("central", ascending=False)
        shown = top.head(18)
        rest = top.iloc[18:]
        loss_total = top["central"].sum()
        rows = [
            [
                theme.esc(r.name) + (' <span class="flag">⚑ review</span>' if r.flagged else ""),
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
        theme.ledger(["Asset", "% of value", "% of loss"], rows, numeric={1, 2}, raw_html={0})

    row3_left, row3_right = st.columns([7, 5], gap="small")
    with row3_left, st.container(border=True, key="panel-time"):
        theme.panel_header(f"{metric_word} over time", "% of portfolio value")
        band = st.radio(
            "Shaded range",
            ["combined", "climate"],
            label_visibility="collapsed",
            horizontal=True,
            format_func={"combined": "All sources", "climate": "Climate models only"}.get,
        )
        st.plotly_chart(charts.trajectory(flood_totals, band=band), width="stretch", config=PLOTLY_CONFIG)
        with st.expander("Table view"):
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
    with row3_right, st.container(border=True, key="panel-heat"):
        theme.panel_header("Heat", "operating cost pressure")
        if result.heat is not None and len(result.heat.totals):
            ht = result.heat.totals.set_index(["scenario", "horizon", "metric"])

            def heat_value(metric_name: str, fmt: str, h: str = horizon) -> tuple[str, str | None]:
                key = (scenario, h, metric_name)
                if key not in ht.index:
                    return "n/a", "data runs to 2050" if metric_name.startswith("work") else None
                r = ht.loc[key]
                return fmt.format(r.central), f"models: {fmt.format(r.low)} to {fmt.format(r.high)}"

            wl_h = horizon if (scenario, horizon, "work_loss_change_pp") in ht.index else "2050"
            wl, wl_note = heat_value("work_loss_change_pp", "{:+.1f} pp", wl_h)
            cdd, cdd_note = heat_value("cdd_change_pct", "{:+.0f}%")
            theme.kpi_rows(
                [
                    (f"Work hours lost, change ({wl_h})", "heat", wl, wl_note),
                    (f"Cooling demand, change ({horizon})", "heat", cdd, cdd_note),
                ]
            )
            st.markdown(
                '<div class="note">Change from each climate model\'s own historical run, value-weighted. Work '
                "hours assume un-cooled conditions. Details in the Heat tab.</div>",
                unsafe_allow_html=True,
            )
        else:
            st.markdown('<div class="note">No heat results.</div>', unsafe_allow_html=True)

# --------------------------------------------------------------------------- Assets

with tabs[1]:
    c1, c2 = st.columns([1, 1])
    with c1, st.container(border=True, key="panel-conc"):
        theme.panel_header("Concentration", f"{metric_word}, {unit} millions")
        st.plotly_chart(charts.concentration(sel_assets, money_unit=unit), width="stretch", config=PLOTLY_CONFIG)
        st.markdown('<div class="note">Red bars are flagged for review.</div>', unsafe_allow_html=True)
    with c2, st.container(border=True, key="panel-hazard-assets"):
        theme.panel_header("By hazard, top assets", "% of value")
        hz_assets = assets[
            (assets["metric"] == metric)
            & (assets["scenario"] == scenario)
            & (assets["horizon"] == horizon)
            & (assets["hazard"] != TOTAL)
        ].pivot_table(index="asset_id", columns="hazard", values="central_pct")
        order = sel_assets.sort_values("central", ascending=False)["asset_id"].head(15)
        theme.ledger(
            ["Asset", "Coastal", "Riverine"],
            [
                [
                    theme.esc(names[a]),
                    f"{hz_assets.at[a, COASTAL]:.2f}%" if COASTAL in hz_assets else "",
                    f"{hz_assets.at[a, RIVERINE]:.2f}%" if RIVERINE in hz_assets else "",
                ]
                for a in order
                if a in hz_assets.index
            ],
            numeric={1, 2},
            raw_html={0},
        )
    st.markdown('<div class="panel-h" style="margin-top:18px"><span>All assets</span></div>', unsafe_allow_html=True)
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
            "value": st.column_config.NumberColumn(format="%.0f"),
            "central": st.column_config.NumberColumn(f"loss ({unit})", format="%.0f"),
            **{
                c: st.column_config.NumberColumn(c.replace("_pct", " %"), format="%.2f")
                for c in table.columns
                if c.endswith("_pct")
            },
        },
    )
    st.download_button(
        "Download all results (CSV)",
        result.assets.merge(portfolio[["asset_id", "name", "country"]], on="asset_id").to_csv(index=False),
        "stress_test_results.csv",
    )

# --------------------------------------------------------------------------- Asset detail

with tabs[2]:
    default = sel_assets.sort_values("central", ascending=False)["asset_id"].iloc[0]
    asset_id = st.selectbox(
        "Asset",
        list(portfolio["asset_id"]),
        index=list(portfolio["asset_id"]).index(default),
        format_func=lambda a: f"{names[a]} ({a})",
    )
    row = portfolio.set_index("asset_id").loc[asset_id]
    st.caption(
        f"{row['country'] or row['region']} · {row['asset_type']} · value {fmt_money(row['value'], unit)} · "
        f"floor {row['elevation_m']:.1f} m · damageable share {row['structure_share']:.0%}"
    )
    for reason in result.review.loc[result.review["asset_id"] == asset_id, "reason"]:
        st.warning(f"Flagged for review: {reason}", icon="⚠️")
    a = assets[(assets["asset_id"] == asset_id) & (assets["hazard"] == TOTAL)]
    pivot = a.assign(when=a["scenario"].map(charts.SCENARIO_NAMES) + " " + a["horizon"].map(charts.HORIZON_LABELS))
    pivot.loc[pivot["scenario"] == "baseline", "when"] = "Today"
    st.dataframe(
        pivot.pivot_table(index="when", columns="metric", values="central_pct")
        .rename(columns=METRIC_LABELS)
        .style.format("{:.2f}%"),
        width="stretch",
    )
    cols = st.columns(2)
    prot = result.protection.set_index(["asset_id", "hazard"])
    for col, hazard in zip(cols, [RIVERINE, COASTAL]):
        with col:
            d = result.depths[(result.depths["asset_id"] == asset_id) & (result.depths["hazard"] == hazard)]
            design_rp = prot.loc[(asset_id, hazard), "protection_rp"] if (asset_id, hazard) in prot.index else np.nan
            design_depth = None
            if not np.isnan(design_rp) and design_rp <= RETURN_PERIODS[-1] and len(d):
                anchor = (
                    d[d["scenario"] == "baseline"]
                    if hazard == COASTAL
                    else d[(d["scenario"] == scenario) & (d["horizon"] == "2030")]
                )
                if len(anchor):
                    curve = np.median(np.clip(anchor[list(RETURN_PERIODS)].to_numpy(dtype=float), 0, None), axis=0)
                    design_depth = float(np.interp(np.log(design_rp), np.log(RETURN_PERIODS), curve)) or None
            st.markdown(
                f"**{HAZARD_NAMES[hazard]}** · design standard "
                + ("none" if np.isnan(design_rp) else f"1-in-{design_rp:,.0f} yr")
            )
            fut = d[(d["scenario"] == scenario) & (d["horizon"] == horizon)]
            if len(fut) and not np.isnan(design_rp):
                st.caption(
                    f"Effective protection in {charts.SCENARIO_NAMES[scenario]} {horizon}: "
                    f"1-in-{fut['protection_rp'].min():,.0f} to 1-in-{fut['protection_rp'].max():,.0f} yr "
                    "across models"
                )
            st.plotly_chart(
                charts.depth_curves(d, RETURN_PERIODS, scenario, horizon, float(row["elevation_m"]), design_depth),
                width="stretch",
                config=PLOTLY_CONFIG,
            )
    if result.heat is not None:
        h = result.heat.assets[result.heat.assets["asset_id"] == asset_id]
        if len(h):
            st.markdown("**Heat**")
            h = h.assign(when=h["scenario"].map(charts.SCENARIO_NAMES) + " " + h["horizon"].map(charts.HORIZON_LABELS))
            st.dataframe(h.pivot_table(index="when", columns="metric", values="central").round(2), width="stretch")

# --------------------------------------------------------------------------- Heat

with tabs[3]:
    if result.heat is None or result.heat.totals.empty:
        st.info("No heat results.")
    else:
        ht = result.heat.totals
        st.markdown(
            "Heat does not damage assets the way floods do; it raises operating costs. Two indicators, each "
            "measured against the same climate model's own historical run so model bias cancels out."
        )
        c1, c2 = st.columns(2)
        for col, metric_name, title, unit_label in (
            (c1, "work_loss_change_pp", "Change in work hours lost to heat stress", "percentage points"),
            (c2, "cdd_change_pct", "Change in cooling demand (degree days > 18 °C)", "%"),
        ):
            with col:
                st.subheader(title)
                t = ht[ht["metric"] == metric_name].copy()
                base_row = pd.DataFrame(
                    [
                        {
                            "scenario": "baseline",
                            "horizon": "baseline",
                            "central_pct": 0.0,
                            "low_pct": 0.0,
                            "high_pct": 0.0,
                            "combined_low_pct": 0.0,
                            "combined_high_pct": 0.0,
                        }
                    ]
                )
                t = t.rename(columns={"central": "central_pct", "low": "low_pct", "high": "high_pct"})
                t["combined_low_pct"], t["combined_high_pct"] = t["low_pct"], t["high_pct"]
                fig = charts.trajectory(
                    pd.concat([base_row, t], ignore_index=True),
                    band="climate",
                    unit=" pp" if unit_label != "%" else "%",
                )
                fig.update_yaxes(title_text="Change vs. today (pp)" if unit_label != "%" else "Change vs. today (%)")
                st.plotly_chart(fig, width="stretch", config=PLOTLY_CONFIG)
                with st.expander("Table view"):
                    st.dataframe(
                        t[["scenario", "horizon", "low_pct", "central_pct", "high_pct"]].round(2),
                        hide_index=True,
                        width="stretch",
                    )
        today = ht[(ht["metric"] == "work_loss_pct") & (ht["scenario"] == "baseline")]
        if len(today):
            st.caption(
                f"Work hours lost today: {today['central'].iloc[0]:.1f}% (value-weighted). The indicator assumes "
                "outdoor or un-cooled conditions, so it overstates losses at air-conditioned sites. Work-loss "
                "projections stop at 2050; cooling demand runs to 2080."
            )
        money = ht[ht["metric"].isin(["labour_cost_increase", "cooling_cost_increase"])]
        if len(money):
            st.subheader("In money (assets that supplied costs)")
            st.dataframe(money.round(0), hide_index=True, width="stretch")
        else:
            st.caption("Add `annual_labour_cost` or `annual_cooling_cost` columns to express heat in money.")

# --------------------------------------------------------------------------- Review & data quality

with tabs[4]:
    st.subheader("Assets flagged for review")
    if len(result.review):
        st.dataframe(result.review, hide_index=True, width="stretch")
    else:
        st.success("No assets flagged.")
    st.subheader("Data warnings")
    if result.warnings:
        st.dataframe(pd.DataFrame({"warning": result.warnings}), hide_index=True, width="stretch")
    else:
        st.success("No data warnings.")
    st.subheader("Flood defences used")
    p = result.protection.assign(
        asset=result.protection["asset_id"].map(names), hazard=result.protection["hazard"].map(HAZARD_NAMES)
    )
    st.dataframe(
        p.pivot_table(index="asset", columns="hazard", values="protection_rp").describe().round(0), width="stretch"
    )
    st.caption(
        "If every asset shows the same standard, the default comes from a national value in FLOPROS, not "
        "from site data. Supply flood_protection_rp where you know better: defences are the single "
        "biggest lever on the result."
    )

# --------------------------------------------------------------------------- Method

with tabs[5]:
    st.markdown((ROOT / "README.md").read_text().split("## Method", 1)[1].split("## Project layout", 1)[0])
