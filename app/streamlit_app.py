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

from stresstest import PointCache, PortfolioError, quality, run, validate  # noqa: E402
from stresstest.config import DATA_DIR, DEFAULT_CACHE_PATH, FUTURE_YEARS  # noqa: E402
from stresstest.engine import REVIEW_EAL_PCT, TOTAL  # noqa: E402
from stresstest.hazards.flood import COASTAL, RETURN_PERIODS, RIVERINE  # noqa: E402
from stresstest.hazards.heat import WORK_LOSS_YEARS  # noqa: E402
from stresstest.protection import PROTECTION_MODES  # noqa: E402

st.set_page_config(page_title="Climate Portfolio Stress Tester", page_icon="🌊", layout="wide")
theme.inject()

# Every CSV in data/portfolios is offered; the menu name comes from the file name.
# Every CSV in data/portfolios is offered, largest first; the menu name comes from the file name.
PORTFOLIOS = {
    path.stem.replace("_", " ").title(): path
    for path in sorted((DATA_DIR / "portfolios").glob("*.csv"), key=lambda f: -f.stat().st_size)
}
HORIZONS = [str(y) for y in FUTURE_YEARS]
WORK_LOSS_LAST = str(max(WORK_LOSS_YEARS))
PLOTLY_CONFIG = {"displayModeBar": False}
HAZARD_NAMES = {RIVERINE: "Riverine Flood", COASTAL: "Coastal Flood", TOTAL: "Flood (Total)"}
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
):
    portfolio = validate(pd.read_csv(io.BytesIO(csv_bytes)), default_structure_share=structure_share)
    if defence_override:
        portfolio["flood_protection_rp"] = defence_override
    if raise_ids and raise_m:
        sel = portfolio["asset_id"].isin(raise_ids)
        portfolio.loc[sel, "elevation_m"] = portfolio.loc[sel, "elevation_m"] + raise_m
    return run(portfolio, PointCache(DEFAULT_CACHE_PATH), protection=protection, dynamic_protection=dynamic)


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
    for div, suffix in ((1e9, "bn"), (1e6, "M"), (1e3, "k")):
        if abs(v) >= div:
            return f"{prefix}{v / div:,.{0 if abs(v) / div >= 100 else 1}f}{suffix}"
    return f"{prefix}{v:,.0f}"


# --------------------------------------------------------------------------- sidebar: portfolio & assumptions

with st.sidebar:
    st.header("Portfolio")
    choice = st.radio("Portfolio", [*PORTFOLIOS, UPLOAD], label_visibility="collapsed")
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

    st.header("Assumptions")
    protection = st.selectbox(
        "Default Flood Defences",
        list(PROTECTION_MODES),
        format_func=PROTECTION_TITLES.get,
        help="Applies where the portfolio gives no flood_protection_rp.",
    )
    dynamic = st.toggle(
        "Defences Keep Their Height as Floods Worsen",
        value=True,
        help="On: a defence built for today's 100-year flood protects against a less rare event in "
        "a wetter future. Off: it keeps its return period (understates climate change).",
    )
    structure_share = st.slider(
        "Damageable Share of Value (Where Blank)",
        0.1,
        1.0,
        1.0,
        0.05,
        help="Floods damage structures and contents, not land.",
    )

    st.header("Adaptation Measures")
    st.caption("Test protective investments. Headline figures show the change against no adaptation.")
    preview = validate(pd.read_csv(io.BytesIO(csv_bytes)))
    override_on = st.checkbox("Upgrade Flood Defences Across the Portfolio")
    defence_override = (
        float(st.select_slider("Defence Standard (Return Period, Years)", [10, 25, 50, 100, 250, 500, 1000], value=100))
        if override_on
        else None
    )
    raise_ids = tuple(
        st.multiselect(
            "Elevate Selected Assets",
            preview["asset_id"],
            placeholder="Select Assets",
            format_func=lambda a: preview.set_index("asset_id").at[a, "name"],
        )
    )
    raise_m = st.slider("Elevation Increase (m)", 0.0, 3.0, 1.0, 0.25) if raise_ids else 0.0

try:
    with st.spinner("Running the stress test…"):
        result = compute(csv_bytes, protection, dynamic, structure_share, defence_override, raise_ids, raise_m)
        whatif_active = bool(defence_override or (raise_ids and raise_m))
        reference = compute(csv_bytes, protection, dynamic, structure_share, None, (), 0.0) if whatif_active else None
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
scenario = f1.selectbox("Scenario", ["ssp585", "ssp245"], format_func=charts.SCENARIO_NAMES.get)
horizon = f2.selectbox("Horizon", HORIZONS[::-1])
metric = f3.radio("Flood Metric", ["eal", "loss_rp100", "loss_rp250"], format_func=METRIC_TITLES.get, horizontal=True)
is_eal = metric == "eal"

with masthead_slot.container():
    theme.masthead(f"Physical climate risk : {charts.SCENARIO_NAMES[scenario]} · {horizon}")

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
tabs = st.tabs(["Dashboard", "Assets", "Asset Detail", "Heat", "Review & Data Quality", "Method"])

# --------------------------------------------------------------------------- Dashboard

with tabs[0]:
    row1_left, row1_right = st.columns([5, 7], gap="small")
    with row1_left, st.container(border=True, key="panel-glance"):
        theme.panel_header("Numbers at a Glance", metric_word)
        change_pp = sel_total.central_pct - base_total.central_pct
        theme.kpi_rows(
            [
                (
                    f"{'Annual' if is_eal else 'Event'} loss ({unit})",
                    "loss",
                    fmt_money(sel_total.central, ""),
                    whatif_note or ("Per Year, Central Estimate" if is_eal else "Sum Over Assets: Upper Bound"),
                ),
                ("Share of value", "pct", f"{sel_total.central_pct:.2f}%", f"{change_pp:+.2f} pp vs. Today"),
                (
                    "Range, all sources",
                    "range",
                    f"{sel_total.combined_low_pct:.2f}–{sel_total.combined_high_pct:.2f}%",
                    None,
                ),
                ("Assets with loss", "pin", f"{len(exposed)} / {len(portfolio)}", f"Top 10 Carry {top10_share:.0f}%"),
                ("Flagged for review", "flag", f"{result.review['asset_id'].nunique()}", None),
            ]
        )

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
                    for h in (COASTAL, RIVERINE)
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

    row2_left, row2_right = st.columns([7, 5], gap="small")
    with row2_left, st.container(border=True, key="panel-map"):
        theme.panel_header("Asset Locations", f"Shade: {metric_word}")
        m = sel_assets.merge(portfolio[["asset_id", "lat", "lon", "value"]], on="asset_id")
        # A web map: it fills the panel at any screen size. Height matches the 14-row ledger beside it.
        # Zoom is chosen for a narrow panel, so every asset stays in view on smaller screens.
        st.pydeck_chart(charts.asset_map(m, metric_word.lower(), width=330), height=540)
        st.markdown(charts.map_legend_html(metric_word), unsafe_allow_html=True)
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
                    ("Work Hours Lost", wl, f"Change to {wl_h} · {wl_note}", False),
                    ("Cooling Demand", cdd, f"Change to {horizon} · {cdd_note}", False),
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

# --------------------------------------------------------------------------- Assets

with tabs[1]:
    c1, c2 = st.columns([1, 1])
    with c1, st.container(border=True, key="panel-conc"):
        theme.panel_header("Concentration", f"{unit} Millions")
        st.plotly_chart(
            charts.concentration(sel_assets, money_unit=unit, metric_title=metric_word),
            width="stretch",
            config=PLOTLY_CONFIG,
        )
        st.markdown('<div class="note">Red: flagged for review.</div>', unsafe_allow_html=True)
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

with tabs[2]:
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
        design = prot_now.at[(asset_id, dominant), "protection_rp"]
        eff = d_sel.loc[d_sel["hazard"] == dominant, "protection_rp"].median()
        defence_value = "None" if np.isnan(design) else f"1-in-{design:,.0f} → {eff:,.0f}"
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
                    "1-in-100 Year Flood Loss",
                    f"{asset_pct(scenario, horizon, 'loss_rp100'):.1f}%",
                    f"% of value, {charts.SCENARIO_NAMES[scenario]} {horizon}",
                    False,
                ),
                (
                    "Defences Hold To (Years)",
                    defence_value,
                    f"{HAZARD_NAMES[dominant]}: design → {horizon} (model median)",
                    False,
                ),
            ]
        )
        title = "Why This Asset Is Flagged" if is_flagged else exp["headline"]
        theme.callout(title, exp["points"], exp["actions"] if is_flagged else [], calm=not is_flagged)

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

# --------------------------------------------------------------------------- Heat

with tabs[3]:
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

# --------------------------------------------------------------------------- Review & data quality

with tabs[4]:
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
                f'<div class="bar-cell"><div class="bar" style="width:{counts[h][i] / top * 120:.0f}px;'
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
                        f'<div class="bar-cell"><div class="bar" style="width:{r.worst_pct / top_pct * 110:.0f}px;'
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

    with st.expander("Audit Detail (Raw Messages)"):
        st.dataframe(result.review.rename(columns=str.title), hide_index=True, width="stretch")
        st.dataframe(pd.DataFrame({"Warning": result.warnings}), hide_index=True, width="stretch")

# --------------------------------------------------------------------------- Method

with tabs[5]:
    st.markdown((ROOT / "README.md").read_text().split("## Method", 1)[1].split("## Project layout", 1)[0])

# --------------------------------------------------------------------------- footer

theme.footer(
    [
        ("Portfolio", f"{choice} · {len(portfolio)} assets · {fmt_money(total_value, unit)}"),
        ("Coverage", coverage_text(portfolio)),
        (
            "Data Sources",
            "WRI Aqueduct Floods v2 · FLOPROS · JRC global depth-damage functions · OS-Climate CMIP6 heat indicators",
        ),
        (
            "Basis",
            f"{PROTECTION_TITLES[protection]} · "
            + ("defence heights held fixed" if dynamic else "defence return periods held fixed")
            + " · screening-grade, ~1 km flood resolution",
        ),
    ]
)
