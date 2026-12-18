"""Plotly figures for the dashboard.

Colours: a validated teal / terracotta pair for the two scenarios (checked on
the cream paper colour), a single-hue warm-grey ramp for magnitudes, ink for
single-series bars, and red only for review flags. Marks are thin, grids are hairlines, and
every chart has a table view in the app.
"""

from __future__ import annotations

import json
from functools import lru_cache

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import pydeck as pdk
from theme import CRITICAL, GREY_RAMP, HAIRLINE, INK, INK_2, PAPER, SCENARIO_COLOURS

from stresstest.config import FUTURE_YEARS, REFERENCE_DIR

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
    kwargs.setdefault("margin", dict(l=8, r=8, t=8, b=8))
    fig.update_layout(
        height=height,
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
    totals: pd.DataFrame,
    metric_col: str = "central_pct",
    band: str = "combined",
    unit: str = "%",
    height: int = 340,
) -> go.Figure:
    """Portfolio metric over time, one line per scenario, shaded uncertainty band.

    ``totals`` rows: scenario, horizon, central_pct, low_pct, high_pct, combined_low_pct, combined_high_pct.
    """
    lo_col, hi_col = ("combined_low_pct", "combined_high_pct") if band == "combined" else ("low_pct", "high_pct")
    base = totals[totals["scenario"] == "baseline"].iloc[0]
    end_labels: list[str] = []
    end_points: list[tuple[float, int]] = []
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
        # Value only: the legend names the line, which keeps labels short enough for narrow panels.
        end_labels.append(f"{central[-1]:.{1 if abs(central[-1]) >= 10 else 2}f}{unit}")
        end_points.append((float(central[-1]), len(x) - 1))
    # Direct labels at the line ends, nudged apart (in pixels) when two lines finish close together.
    y_top = float(np.nanmax([*totals[metric_col], *totals[hi_col]])) or 1.0
    order = sorted(range(len(end_points)), key=lambda k: end_points[k][0])
    shifts = [0.0] * len(end_points)
    for prev, k in zip(order, order[1:]):
        if abs(end_points[k][0] - end_points[prev][0]) < 0.06 * y_top:
            shifts[k] = shifts[prev] + 15
    for (y_end, x_end), text, shift in zip(end_points, end_labels, shifts):
        fig.add_annotation(
            x=x_end,
            y=y_end,
            text=text,
            showarrow=False,
            xanchor="left",
            xshift=10,
            yshift=shift,
            font=dict(color=INK, size=12),
        )
    # End labels sit in the right margin, sized to the longest label so they are never clipped.
    right = 24 + 7 * max((len(t) for t in end_labels), default=0)
    _layout(fig, height=height, hovermode="closest", margin=dict(l=8, r=right, t=8, b=8))
    fig.update_yaxes(title_text="% of Portfolio Value per Year" if unit == "%" else unit, rangemode="tozero")
    # Category axis: otherwise Plotly reads "2030" as a number and drops "Today".
    present = ["Today", *[HORIZON_LABELS[h] for h in HORIZON_ORDER[1:] if h in set(totals["horizon"])]]
    fig.update_xaxes(
        type="category", categoryorder="array", categoryarray=present, range=[-0.2, len(present) - 1 + 0.2]
    )
    return fig


def annual_loss(paths: pd.DataFrame, unit: str, reference: str, height: int = 300) -> go.Figure:
    """Expected credit loss in each year as today's loans run off, one line per scenario.

    ``paths`` rows: scenario, year, el (money). ``reference`` names the today's-climate path, drawn as a
    dashed grey line for comparison.
    """
    fig = go.Figure()
    scale, suffix = (1e9, "bn") if paths["el"].max() >= 1e9 else (1e6, "M")
    names = {**SCENARIO_NAMES, reference: "Today's Climate"}
    for scenario in [reference, *[s for s in SCENARIO_COLOURS if s in set(paths["scenario"])]]:
        rows = paths[paths["scenario"] == scenario].sort_values("year")
        if rows.empty:
            continue
        ref = scenario == reference
        colour = BASELINE_COLOUR if ref else SCENARIO_COLOURS[scenario]
        fig.add_trace(
            go.Scatter(
                x=rows["year"],
                y=rows["el"] / scale,
                mode="lines",
                name=names[scenario],
                line=dict(color=colour, width=1.5 if ref else 2, dash="dash" if ref else "solid"),
                hovertemplate=f"<b>{names[scenario]}</b> %{{x}}<br>{unit} %{{y:,.2f}}{suffix}<extra></extra>",
            )
        )
    _layout(fig, height=height, hovermode="x unified")
    fig.update_yaxes(title_text=f"Expected Loss ({unit} {suffix} a Year)", rangemode="tozero")
    fig.update_xaxes(dtick=5)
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
    fig.update_xaxes(showgrid=True, gridcolor=GRID)  # the unit is in the panel header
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
            annotation_text=f"Design Depth {design_depth:.2f} m",
            # Below the line at the right the plot is empty: both curves have crossed it by then.
            annotation_position="bottom right",
            annotation_font_size=11,
            annotation_font_color=INK_2,
        )
    _layout(fig, height=300, legend=dict(orientation="h", yanchor="bottom", y=1.04, x=0, font=dict(color=INK_2)))
    fig.update_xaxes(
        type="log",
        title_text="Return Period (Years, Log Scale)",
        tickvals=rp,
        ticktext=[f"{int(r)}" for r in rp],
        tickangle=0,
        tickfont=dict(size=10),
    )
    fig.update_yaxes(title_text="Flood Depth (m)", rangemode="tozero")
    return fig


OCEAN = "#d4e3d7"
LAND = "#e4e0d6"


def _rgb(hex_colour: str, alpha: int = 255) -> list[int]:
    h = hex_colour.lstrip("#")
    return [int(h[k : k + 2], 16) for k in (0, 2, 4)] + [alpha]


@lru_cache(maxsize=1)
def _countries() -> dict:
    with open(REFERENCE_DIR / "countries_110m.geojson") as fh:
        return json.load(fh)


def _view_state(lats: pd.Series, lons: pd.Series, width: int, height: int) -> pdk.ViewState:
    """Web-Mercator centre and zoom that frame the points with a margin.

    The map always fills its box (it is a web map, not a fixed-shape figure); width and height are
    a typical panel size, used only to pick the zoom.
    """
    lon0, lon1 = float(lons.min()), float(lons.max())
    lat0, lat1 = float(lats.min()), float(lats.max())

    def merc_y(lat: float) -> float:
        return float(np.log(np.tan(np.pi / 4 + np.radians(np.clip(lat, -85, 85)) / 2)))

    lon_span = max(lon1 - lon0, 4.0) * 1.25
    y_span = max(merc_y(lat1) - merc_y(lat0), 0.06) * 1.3
    # At zoom z the world is 512 * 2**z px wide (deck.gl tile size 512).
    zoom_x = np.log2(width * 360 / (512 * lon_span))
    zoom_y = np.log2(height * 2 * np.pi / (512 * y_span))
    yc = (merc_y(lat0) + merc_y(lat1)) / 2
    return pdk.ViewState(
        longitude=(lon0 + lon1) / 2,
        latitude=float(np.degrees(2 * np.arctan(np.exp(yc)) - np.pi / 2)),
        zoom=float(np.clip(min(zoom_x, zoom_y), -1.0, 9)),
        min_zoom=-2,  # world-spanning portfolios in narrow panels need to zoom out past deck.gl's default of 0
    )


def asset_map(df: pd.DataFrame, value_label: str, width: int = 680, height: int = 540) -> pdk.Deck:
    """Assets on a quiet base map drawn from Natural Earth: size = asset value, shade = loss as % of value.

    ``df`` columns: name, lat, lon, value, central_pct, flagged. No tile server is used.
    """
    bins = [0, 0.1, 0.5, 1, 2, 5]
    shade_idx = np.clip(np.searchsorted(bins, df["central_pct"].to_numpy(), side="right") - 1, 0, len(GREY_RAMP) - 1)
    pts = df.assign(
        fill=[_rgb(GREY_RAMP[k]) if v > 0 else [0, 0, 0, 0] for k, v in zip(shade_idx, df["central_pct"])],
        line=[_rgb(PAPER) if v > 0 else _rgb(AXIS) for v in df["central_pct"]],
        radius=4 + 15 * np.sqrt(df["value"] / df["value"].max()),
        pct_text=df["central_pct"].map("{:.2f}%".format),
        flag_text=np.where(df["flagged"], "Flagged for review", ""),
    )
    layers = [
        # Sea: one polygon under everything, so any visible area is map, never blank.
        pdk.Layer(
            "PolygonLayer",
            [{"polygon": [[-540, -85], [540, -85], [540, 85], [-540, 85]]}],
            get_polygon="polygon",
            get_fill_color=_rgb(OCEAN),
            stroked=False,
        ),
        pdk.Layer(
            "GeoJsonLayer",
            _countries(),
            get_fill_color=_rgb(LAND),
            get_line_color=_rgb(PAPER),
            line_width_min_pixels=0.8,
            stroked=True,
            filled=True,
            wrap_longitude=True,
        ),
        pdk.Layer(
            "ScatterplotLayer",
            pts,
            get_position=["lon", "lat"],
            get_fill_color="fill",
            get_line_color="line",
            get_radius="radius",
            radius_units='"pixels"',  # quoted: pydeck reads a bare string as a data column
            stroked=True,
            line_width_min_pixels=1.2,
            pickable=True,
        ),
    ]
    return pdk.Deck(
        layers=layers,
        initial_view_state=_view_state(df["lat"], df["lon"], width, height),
        map_provider=None,  # no tile server: the base map is drawn from Natural Earth above
        map_style=None,
        tooltip={
            "html": "<b>{name}</b><br/>{pct_text} of value (" + value_label + ")<br/>{flag_text}",
            "style": {
                "backgroundColor": PAPER,
                "color": INK,
                "border": f"1px solid {INK}",
                "fontFamily": FONT,
                "fontSize": "12px",
            },
        },
    )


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
