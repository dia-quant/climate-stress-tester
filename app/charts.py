"""Plotly figures for the dashboard.

Colours follow a validated categorical palette: slot 1 (blue) and slot 2
(orange) for the two scenarios, a single-hue blue ramp for magnitudes, and the
status red only for review flags. Marks are thin, grids are hairlines, and
every chart has a table view in the app.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go

INK = "#191919"
INK_2 = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
SCENARIO_COLOURS = {"ssp245": "#257de0", "ssp585": "#f47230"}
SCENARIO_NAMES = {"ssp245": "SSP2-4.5", "ssp585": "SSP5-8.5", "baseline": "Today"}
BASELINE_COLOUR = "#666666"
CRITICAL = "#dc3c3d"
BLUE_RAMP = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
HORIZON_ORDER = ["baseline", "2030", "2050", "2080"]
HORIZON_LABELS = {"baseline": "Today", "2030": "2030", "2050": "2050", "2080": "2080"}


def _rgba(hex_colour: str, alpha: float) -> str:
    h = hex_colour.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"


def _layout(fig: go.Figure, height: int = 340, **kwargs) -> go.Figure:
    kwargs.setdefault("legend", dict(orientation="h", yanchor="bottom", y=1.02, x=0, font=dict(color=INK_2)))
    fig.update_layout(
        height=height,
        margin=dict(l=8, r=8, t=8, b=8),
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        font=dict(family="system-ui, -apple-system, Segoe UI, sans-serif", color=INK, size=13),
        hoverlabel=dict(bgcolor="#ffffff", bordercolor=AXIS, font=dict(color=INK)),
        **kwargs,
    )
    fig.update_xaxes(showgrid=False, linecolor=AXIS, tickfont=dict(color=INK_2), title_font=dict(color=INK_2))
    fig.update_yaxes(
        gridcolor=GRID, zeroline=False, linecolor=AXIS, tickfont=dict(color=INK_2), title_font=dict(color=INK_2)
    )
    return fig


def trajectory(
    totals: pd.DataFrame, metric_col: str = "central_pct", band: str = "combined", unit: str = "%"
) -> go.Figure:
    """Portfolio metric over time, one line per scenario, shaded uncertainty band.

    ``totals`` rows: scenario, horizon, central_pct, low_pct, high_pct, combined_low_pct, combined_high_pct.
    """
    lo_col, hi_col = ("combined_low_pct", "combined_high_pct") if band == "combined" else ("low_pct", "high_pct")
    base = totals[totals["scenario"] == "baseline"].iloc[0]
    fig = go.Figure()
    for scenario in [s for s in SCENARIO_COLOURS if s in set(totals["scenario"])]:
        rows = totals[totals["scenario"] == scenario].copy()
        rows["order"] = rows["horizon"].map(HORIZON_ORDER.index)
        rows = rows.sort_values("order")
        x = ["Today", *rows["horizon"].map(HORIZON_LABELS)]
        central = [base[metric_col], *rows[metric_col]]
        low = [base[lo_col], *rows[lo_col]]
        high = [base[hi_col], *rows[hi_col]]
        colour = SCENARIO_COLOURS[scenario]
        name = SCENARIO_NAMES[scenario]
        fig.add_trace(
            go.Scatter(
                x=x + x[::-1],
                y=high + low[::-1],
                mode="lines",
                fill="toself",
                fillcolor=_rgba(colour, 0.12),
                line=dict(width=0),
                hoverinfo="skip",
                showlegend=False,
            )
        )
        fig.add_trace(
            go.Scatter(
                x=x,
                y=central,
                mode="lines+markers",
                name=name,
                line=dict(color=colour, width=2),
                marker=dict(size=8, color=colour, line=dict(color="#ffffff", width=2)),
                customdata=np.stack([low, high], axis=1),
                hovertemplate=f"<b>{name}</b> %{{x}}<br>Central %{{y:.2f}}{unit}<br>"
                f"Range %{{customdata[0]:.2f}} – %{{customdata[1]:.2f}}{unit}<extra></extra>",
            )
        )
        fig.add_annotation(
            x=len(x) - 1,
            y=central[-1],
            text=f"{name}  {central[-1]:.2f}{unit}",
            showarrow=False,
            xanchor="left",
            xshift=10,
            font=dict(color=INK, size=12),
        )
    _layout(fig, hovermode="closest")
    fig.update_yaxes(title_text="% of portfolio value per year" if unit == "%" else unit, rangemode="tozero")
    # Category axis: otherwise Plotly reads "2030" as a number and drops "Today".
    present = ["Today", *[HORIZON_LABELS[h] for h in HORIZON_ORDER[1:] if h in set(totals["horizon"])]]
    fig.update_xaxes(
        type="category", categoryorder="array", categoryarray=present, range=[-0.2, len(present) - 1 + 0.9]
    )
    return fig


def source_ranges(sources: pd.DataFrame, total_value: float) -> go.Figure:
    """Uncertainty by source: low-high range per source with the shared central marker."""
    order = ["climate", "vulnerability", "protection", "combined"]
    labels = {
        "climate": "Climate models",
        "vulnerability": "Damage curves (±1 sd)",
        "protection": "Flood defences (FLOPROS max–min)",
        "combined": "All sources combined",
    }
    s = sources.set_index("source").reindex(order).dropna(subset=["central"])
    y = [labels[i] for i in s.index][::-1]
    low = (s["low"] / total_value * 100).to_numpy()[::-1]
    high = (s["high"] / total_value * 100).to_numpy()[::-1]
    central = (s["central"] / total_value * 100).to_numpy()[::-1]
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            y=y,
            x=high - low,
            base=low,
            orientation="h",
            width=0.35,
            marker=dict(color=BLUE_RAMP[2], cornerradius=4),
            name="Range",
            customdata=np.stack([low, high], axis=1),
            hovertemplate="%{y}<br>%{customdata[0]:.2f}% – %{customdata[1]:.2f}%<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            y=y,
            x=central,
            mode="markers",
            name="Central estimate",
            marker=dict(symbol="line-ns", size=22, line=dict(width=3, color=INK)),
            hovertemplate="Central %{x:.2f}%<extra></extra>",
        )
    )
    _layout(fig, height=260, showlegend=False, bargap=0.5)
    fig.update_xaxes(title_text="% of portfolio value", showgrid=True, gridcolor=GRID, rangemode="tozero")
    fig.update_yaxes(showgrid=False)
    return fig


def concentration(assets: pd.DataFrame, n: int = 15, value_col: str = "central", money_unit: str = "") -> go.Figure:
    """Top-n assets by loss, horizontal bars (one series, one colour), review flags marked."""
    top = assets.sort_values(value_col, ascending=False).head(n).iloc[::-1]
    labels = [f"⚠ {nm}" if flag else nm for nm, flag in zip(top["name"], top["flagged"])]
    fig = go.Figure(
        go.Bar(
            y=labels,
            x=top[value_col] / 1e6,
            orientation="h",
            width=0.6,
            marker=dict(color=[CRITICAL if f else "#257de0" for f in top["flagged"]], cornerradius=4),
            customdata=np.stack([top["central_pct"], top["low_pct"], top["high_pct"]], axis=1),
            hovertemplate="<b>%{y}</b><br>%{x:,.1f}M per year<br>%{customdata[0]:.2f}% of value "
            "(climate range %{customdata[1]:.2f}–%{customdata[2]:.2f}%)<extra></extra>",
        )
    )
    _layout(fig, height=max(260, 26 * len(top) + 60), showlegend=False)
    fig.update_xaxes(title_text=f"Expected annual loss, {money_unit} millions per year", showgrid=True, gridcolor=GRID)
    fig.update_yaxes(showgrid=False, automargin=True)
    return fig


def depth_curves(
    depths: pd.DataFrame,
    return_periods: tuple[float, ...],
    scenario: str,
    horizon: str,
    elevation_m: float,
    design_depth: float | None,
) -> go.Figure:
    """Flood depth vs return period for one asset and hazard: today vs the selected scenario (model range)."""
    rp = list(return_periods)
    fig = go.Figure()
    base = depths[depths["scenario"] == "baseline"]
    fut = depths[(depths["scenario"] == scenario) & (depths["horizon"] == horizon)]
    if len(fut):
        vals = np.clip(fut[rp].to_numpy(dtype=float), 0, None)
        colour = SCENARIO_COLOURS.get(scenario, "#257de0")
        fig.add_trace(
            go.Scatter(
                x=rp + rp[::-1],
                y=list(vals.max(axis=0)) + list(vals.min(axis=0))[::-1],
                mode="lines",
                fill="toself",
                fillcolor=_rgba(colour, 0.15),
                line=dict(width=0),
                hoverinfo="skip",
                showlegend=False,
            )
        )
        fig.add_trace(
            go.Scatter(
                x=rp,
                y=np.median(vals, axis=0),
                mode="lines+markers",
                name=f"{SCENARIO_NAMES.get(scenario, scenario)} {horizon}",
                line=dict(color=colour, width=2),
                marker=dict(size=8),
                hovertemplate="1-in-%{x:.0f} yr: %{y:.2f} m<extra></extra>",
            )
        )
    if len(base):
        fig.add_trace(
            go.Scatter(
                x=rp,
                y=np.clip(base[rp].to_numpy(dtype=float)[0], 0, None),
                mode="lines+markers",
                name="Today",
                line=dict(color=BASELINE_COLOUR, width=2),
                marker=dict(size=8),
                hovertemplate="1-in-%{x:.0f} yr: %{y:.2f} m<extra></extra>",
            )
        )
    if elevation_m > 0:
        fig.add_hline(
            y=elevation_m,
            line=dict(color=AXIS, width=1),
            annotation_text=f"Floor level {elevation_m:.1f} m",
            annotation_font_color=INK_2,
        )
    if design_depth:
        fig.add_hline(
            y=design_depth,
            line=dict(color=INK_2, width=1),
            annotation_text=f"Defence design depth {design_depth:.2f} m",
            annotation_position="bottom right",
            annotation_font_color=INK_2,
        )
    _layout(fig, height=300, legend=dict(orientation="h", yanchor="bottom", y=1.04, x=0, font=dict(color=INK_2)))
    fig.update_xaxes(
        type="log", title_text="Return period (years, log scale)", tickvals=rp, ticktext=[f"{int(r)}" for r in rp]
    )
    fig.update_yaxes(title_text="Flood depth (m)", rangemode="tozero")
    return fig
