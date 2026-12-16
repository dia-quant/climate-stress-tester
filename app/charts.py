"""Plotly figures for the dashboard.

Colours: a validated teal / terracotta pair for the two scenarios (checked on
the cream paper colour), a single-hue warm-grey ramp for magnitudes, ink for
single-series bars, and red only for review flags. Marks are thin, grids are hairlines, and
every chart has a table view in the app.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from theme import CRITICAL, GREY_RAMP, HAIRLINE, INK, INK_2, PAPER, SCENARIO_COLOURS

from stresstest.config import FUTURE_YEARS

GRID = HAIRLINE
AXIS = "#a8a294"
SCENARIO_NAMES = {"ssp245": "SSP2-4.5", "ssp585": "SSP5-8.5", "baseline": "Today"}
BASELINE_COLOUR = INK_2
RANGE_FILL = "#b0a999"
FONT = "Space Grotesk, system-ui, -apple-system, Segoe UI, sans-serif"
HORIZON_ORDER = ["baseline", *[str(y) for y in FUTURE_YEARS]]
HORIZON_LABELS = {"baseline": "Today", **{str(y): str(y) for y in FUTURE_YEARS}}


def _rgba(hex_colour: str, alpha: float) -> str:
    h = hex_colour.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"


def _layout(fig: go.Figure, height: int = 340, **kwargs) -> go.Figure:
    kwargs.setdefault("legend", dict(orientation="h", yanchor="bottom", y=1.02, x=0, font=dict(color=INK_2)))
    fig.update_layout(
        height=height,
        margin=dict(l=8, r=8, t=8, b=8),
        paper_bgcolor=PAPER,
        plot_bgcolor=PAPER,
        font=dict(family=FONT, color=INK, size=13),
        hoverlabel=dict(bgcolor=PAPER, bordercolor=INK, font=dict(color=INK, family=FONT)),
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
                marker=dict(size=9, color=colour, line=dict(color=PAPER, width=2)),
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
    fig.update_yaxes(title_text="% of Portfolio Value per Year" if unit == "%" else unit, rangemode="tozero")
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
        "climate": "Climate Models",
        "vulnerability": "Damage Curves",
        "protection": "Flood Defences",
        "combined": "All Sources",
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
            marker=dict(color=RANGE_FILL, cornerradius=4),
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
    _layout(fig, height=220, showlegend=False, bargap=0.5)
    fig.update_xaxes(title_text="% of Portfolio Value", showgrid=True, gridcolor=GRID, rangemode="tozero")
    fig.update_yaxes(showgrid=False)
    return fig


def concentration(
    assets: pd.DataFrame,
    n: int = 15,
    value_col: str = "central",
    money_unit: str = "",
    metric_title: str = "Expected Annual Loss",
) -> go.Figure:
    """Top-n assets by loss, horizontal bars (one series, one colour), review flags marked."""
    top = assets.sort_values(value_col, ascending=False).head(n).iloc[::-1]
    # Flagged assets: red bar and red name, no symbols.
    labels = [
        f'<span style="color:{CRITICAL}">{nm}</span>' if flag else nm for nm, flag in zip(top["name"], top["flagged"])
    ]
    fig = go.Figure(
        go.Bar(
            y=labels,
            x=top[value_col] / 1e6,
            orientation="h",
            width=0.6,
            marker=dict(color=[CRITICAL if f else INK for f in top["flagged"]], cornerradius=4),
            customdata=np.stack([top["central_pct"], top["low_pct"], top["high_pct"]], axis=1),
            hovertemplate="<b>%{y}</b><br>%{x:,.1f}M per year<br>%{customdata[0]:.2f}% of value "
            "(climate range %{customdata[1]:.2f}–%{customdata[2]:.2f}%)<extra></extra>",
        )
    )
    _layout(fig, height=max(260, 26 * len(top) + 60), showlegend=False)
    fig.update_xaxes(title_text=f"{metric_title}, {money_unit} Millions", showgrid=True, gridcolor=GRID)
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
        colour = SCENARIO_COLOURS.get(scenario, INK)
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
            annotation_text=f"Floor Level {elevation_m:.1f} m",
            annotation_font_color=INK_2,
        )
    if design_depth:
        fig.add_hline(
            y=design_depth,
            line=dict(color=INK_2, width=1),
            annotation_text=f"Defence Design Depth {design_depth:.2f} m",
            annotation_position="bottom right",
            annotation_font_color=INK_2,
        )
    _layout(fig, height=300, legend=dict(orientation="h", yanchor="bottom", y=1.04, x=0, font=dict(color=INK_2)))
    fig.update_xaxes(
        type="log", title_text="Return Period (Years, Log Scale)", tickvals=rp, ticktext=[f"{int(r)}" for r in rp]
    )
    fig.update_yaxes(title_text="Flood Depth (m)", rangemode="tozero")
    return fig


OCEAN = "#d4e3d7"


def _mercator_y(lat: float) -> float:
    return float(np.log(np.tan(np.pi / 4 + np.radians(lat) / 2)))


def _inverse_mercator(y: float) -> float:
    return float(np.degrees(2 * np.arctan(np.exp(y)) - np.pi / 2))


def _window(lats: pd.Series, lons: pd.Series, aspect: float, pad: float = 0.12) -> tuple[list[float], list[float]]:
    """Lon/lat ranges around the points whose Mercator shape is width/height = ``aspect``."""
    lon0, lon1 = float(lons.min()), float(lons.max())
    y0, y1 = _mercator_y(float(lats.min())), _mercator_y(float(lats.max()))
    lon_span = max(lon1 - lon0, 4.0) * (1 + 2 * pad)
    y_span = max(y1 - y0, 0.05) * (1 + 2 * pad)
    # Widen whichever axis is short so the window matches the panel's shape.
    if np.radians(lon_span) / y_span < aspect:
        lon_span = np.degrees(y_span * aspect)
    else:
        y_span = np.radians(lon_span) / aspect
    lon_c, y_c = (lon0 + lon1) / 2, (y0 + y1) / 2
    return (
        [lon_c - lon_span / 2, lon_c + lon_span / 2],
        [_inverse_mercator(y_c - y_span / 2), _inverse_mercator(y_c + y_span / 2)],
    )


def asset_map(df: pd.DataFrame, value_label: str, height: int = 440, aspect: float = 1.75) -> go.Figure:
    """Assets as dots on a quiet world map: size = asset value, shade = loss as % of value.

    ``df`` columns: name, lat, lon, value, central_pct, flagged.
    """
    bins = [0, 0.1, 0.5, 1, 2, 5]
    shade_idx = np.clip(np.searchsorted(bins, df["central_pct"].to_numpy(), side="right") - 1, 0, len(GREY_RAMP) - 1)
    colours = np.where(df["central_pct"].to_numpy() > 0, np.array(GREY_RAMP)[shade_idx], "rgba(0,0,0,0)")
    size = 7 + 22 * np.sqrt(df["value"] / df["value"].max())
    fig = go.Figure(
        go.Scattergeo(
            lon=df["lon"],
            lat=df["lat"],
            mode="markers",
            marker=dict(
                size=size, color=colours, line=dict(color=np.where(df["central_pct"] > 0, PAPER, AXIS), width=1.2)
            ),
            customdata=np.stack(
                [df["name"], df["central_pct"], df["flagged"].map({True: "Flagged for review", False: ""})], axis=1
            ),
            hovertemplate="<b>%{customdata[0]}</b><br>%{customdata[1]:.2f}% of value" + f" ({value_label})"
            "<br>%{customdata[2]}<extra></extra>",
        )
    )
    fig.update_geos(
        showland=True,
        landcolor="#e4e0d6",
        showocean=True,
        oceancolor=OCEAN,
        showcountries=True,
        countrycolor=PAPER,
        countrywidth=0.8,
        showcoastlines=False,
        showframe=False,
        showlakes=False,
        bgcolor=OCEAN,
        domain=dict(x=[0, 1], y=[0, 1]),
    )
    span_lon = df["lon"].max() - df["lon"].min()
    if span_lon < 120:
        # Regional portfolio: a Mercator window shaped like the panel, so the map fills it edge to edge.
        lon_range, lat_range = _window(df["lat"], df["lon"], aspect)
        fig.update_geos(projection_type="mercator", lonaxis_range=lon_range, lataxis_range=lat_range)
    else:
        # Spread across continents: zoom to the assets' extent rather than the whole globe.
        fig.update_geos(projection_type="natural earth", fitbounds="locations")
    fig.update_layout(
        height=height,
        margin=dict(l=0, r=0, t=0, b=0),
        paper_bgcolor=OCEAN,
        hoverlabel=dict(bgcolor=PAPER, bordercolor=INK, font=dict(color=INK, family=FONT)),
    )
    return fig


def map_legend_html(value_label: str) -> str:
    """Grey-scale legend in the style of the reference (a ramp with end labels)."""
    stops = ", ".join(GREY_RAMP)
    return (
        '<div style="font-family:Space Grotesk,system-ui,sans-serif;font-size:11px;letter-spacing:.1em;'
        f'text-transform:uppercase;font-weight:600;margin:8px 0 4px">{value_label}, % of asset value</div>'
        f'<div style="height:10px;width:260px;background:linear-gradient(90deg,{stops})"></div>'
        '<div style="display:flex;justify-content:space-between;width:260px;font-size:11px;color:#5f5b53">'
        "<span>&lt;0.1%</span><span>0.5%</span><span>2%</span><span>&ge;5%</span></div>"
        '<div style="font-size:11px;color:#5f5b53;margin-top:4px;padding-bottom:10px">'
        "Hollow: No Loss · Dot Size: Asset Value</div>"
    )
