"""Editorial "report" styling: cream paper, black-ruled panels, letter-spaced caps.

All custom CSS lives here. Panels are ``st.container(border=True, key="panel-…")``;
Streamlit turns the key into a ``st-key-panel-…`` class, which is a stable hook
(unlike its internal data-testid names).
"""

from __future__ import annotations

import html

import streamlit as st

PAPER = "#f4f1ea"
PAPER_2 = "#ebe7dd"
INK = "#1b1b1b"
INK_2 = "#5f5b53"
RULE = "#1b1b1b"
HAIRLINE = "#d6d1c5"
CRITICAL = "#c0392b"

# Validated on PAPER (dataviz validator: all checks pass, light mode).
SCENARIO_COLOURS = {"ssp245": "#009b8f", "ssp585": "#d0603f"}
# Validated pair; coastal/riverine never share a chart with the scenario pair.
HAZARD_COLOURS = {"coastal_flood": "#35609a", "riverine_flood": "#6f9e3a"}
# One-hue (warm grey) ramp for magnitude on the map, light -> dark.
GREY_RAMP = ["#cfc9bc", "#b0a999", "#8f887a", "#6e685d", "#4d4842", "#2b2825"]

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;600;700&display=swap');
:root {{ --ink: {INK}; --ink2: {INK_2}; --paper: {PAPER}; --rule: {RULE}; --hair: {HAIRLINE}; }}
.stApp, [data-testid="stHeader"] {{ background: var(--paper); }}
/* Clear Streamlit's top bar (it overlapped the masthead) */
.block-container {{ padding-top: 4.75rem; padding-bottom: 3rem; max-width: 1400px; }}
h1, h2, h3, .masthead, .panel-h, .kpi-label, .ledger th {{
  font-family: 'Space Grotesk', system-ui, -apple-system, 'Segoe UI', sans-serif;
}}
/* Panels: square, black-ruled */
div[class*="st-key-panel"] {{
  border: 1.5px solid var(--rule) !important; border-radius: 0 !important;
  background: var(--paper); padding: 18px 22px 22px 22px !important; height: 100%;
}}
/* Panels side by side share the height of the tallest one */
[data-testid="stLayoutWrapper"]:has(> div[class*="st-key-panel"]) {{ flex: 1 1 auto !important; }}
.panel-h {{
  font-weight: 600; font-size: 12.5px; letter-spacing: .14em; text-transform: uppercase;
  color: var(--ink); padding-bottom: 10px; margin-bottom: 14px; border-bottom: 1px solid var(--rule);
  display: flex; justify-content: space-between; align-items: baseline;
}}
.panel-h .aside {{ font-weight: 500; color: var(--ink2); letter-spacing: .08em; }}
/* Masthead */
.masthead {{
  display: flex; justify-content: space-between; align-items: center;
  border-bottom: 1.5px solid var(--rule); padding: 4px 0 14px 0; margin-bottom: 14px;
}}
.masthead .brand {{ display: flex; align-items: center; gap: 12px; font-weight: 700; font-size: 15px;
  letter-spacing: .06em; text-transform: uppercase; line-height: 1.1; }}
.masthead .title {{ font-weight: 600; font-size: 17px; letter-spacing: .12em; text-transform: uppercase; }}
.footer {{ margin-top: 28px; border-top: 1.5px solid var(--rule); padding: 14px 0 4px 0;
  display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 24px; }}
.footer .k {{ font-family: 'Space Grotesk', system-ui, sans-serif; font-weight: 600; font-size: 11px;
  letter-spacing: .12em; text-transform: uppercase; color: var(--ink); margin-bottom: 4px; }}
.footer .v {{ font-size: 12.5px; color: var(--ink2); line-height: 1.5; }}
/* Numbers at a glance */
.kpi {{ display: grid; grid-template-columns: minmax(0, 1fr) 30px minmax(0, 1.55fr); align-items: center;
  gap: 14px; margin: 0 0 16px 0; }}
.kpi-label {{ font-weight: 600; font-size: 12px; letter-spacing: .12em; text-transform: uppercase;
  text-align: right; line-height: 1.25; }}
.kpi-icon svg {{ width: 30px; height: 30px; stroke: var(--ink); fill: none; stroke-width: 1.5; }}
.kpi-pill {{ background: var(--ink); color: var(--paper); border-radius: 12px; padding: 9px 10px;
  font-size: clamp(16px, 1.45vw, 25px); font-weight: 500; text-align: center; white-space: nowrap;
  overflow: hidden; text-overflow: clip; font-family: 'Space Grotesk', system-ui, sans-serif; }}
.kpi-note {{ grid-column: 3; font-size: 12px; color: var(--ink2); text-align: center; margin-top: -10px; }}
/* Ledger tables */
table.ledger {{ width: 100%; border-collapse: collapse; font-size: 12.5px; border: none !important;
  margin: 2px 0 6px 0; }}
/* Streamlit gives markdown tables a border on every cell; keep only our horizontal rules */
.ledger th, .ledger td {{ border: none !important; background: transparent !important; }}
.ledger tr {{ background: transparent !important; border: none !important; }}
.ledger th {{ font-weight: 600; font-size: 11px; letter-spacing: .1em; text-transform: uppercase;
  text-align: left; padding: 0 12px 9px 0 !important; border-bottom: 1px solid var(--rule) !important;
  vertical-align: bottom; }}
.ledger th.num, .ledger td.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
.ledger td {{ padding: 7px 12px 7px 0 !important; border-bottom: 1px solid var(--hair) !important; }}
.ledger th:last-child, .ledger td:last-child {{ padding-right: 0 !important; }}
.ledger tr:last-child td {{ border-bottom: none !important; }}
.ledger .muted {{ color: var(--ink2); font-style: italic; }}
.ledger .swatch {{ display: inline-block; width: 11px; height: 11px; border-radius: 50%; margin-right: 8px;
  vertical-align: -1px; }}
.flag {{ color: {CRITICAL}; font-weight: 600; font-size: 11px; letter-spacing: .06em; white-space: nowrap; }}
/* Segmented bar */
.segbar {{ display: flex; height: 26px; gap: 2px; margin: 4px 0 6px 0; }}
.segbar div {{ height: 100%; }}
.segbar div:first-child {{ border-radius: 4px 0 0 4px; }}
.segbar div:last-child {{ border-radius: 0 4px 4px 0; }}
.note {{ font-size: 12px; color: var(--ink2); line-height: 1.5; padding-bottom: 6px; }}
.subhead {{ font-family: 'Space Grotesk', system-ui, sans-serif; font-weight: 600; font-size: 13px;
  color: var(--ink); margin: 2px 0 8px 0; }}
/* Widgets: quieter, square */
div[data-baseweb="select"] > div, .stTextInput input {{
  border-radius: 0 !important; border-color: var(--rule) !important; background: var(--paper) !important; }}
button[data-baseweb="tab"] p {{ font-family: 'Space Grotesk', system-ui, sans-serif; letter-spacing: .1em;
  text-transform: uppercase; font-size: 12.5px; font-weight: 600; }}
[data-testid="stSidebar"] {{ background: {PAPER_2}; border-right: 1.5px solid var(--rule); }}
[data-testid="stExpander"] details {{ border-radius: 0; border-color: var(--hair); }}
</style>
"""

LOGO = f"""<svg width="34" height="34" viewBox="0 0 34 34" aria-hidden="true">
<g fill="none" stroke="{INK}" stroke-width="2.6" stroke-linecap="round">
<path d="M17 3v6M17 25v6M3 17h6M25 17h6M7.1 7.1l4.2 4.2M22.7 22.7l4.2 4.2M7.1 26.9l4.2-4.2M22.7 11.3l4.2-4.2"/>
</g><circle cx="17" cy="17" r="4.2" fill="{INK}"/></svg>"""

ICONS = {
    "loss": '<svg viewBox="0 0 24 24"><rect x="2.5" y="6" width="19" height="12" rx="1.5"/>'
    '<circle cx="12" cy="12" r="2.6"/><path d="M5.5 9v6M18.5 9v6"/></svg>',
    "pct": '<svg viewBox="0 0 24 24"><circle cx="7" cy="7" r="2.5"/><circle cx="17" cy="17" r="2.5"/>'
    '<path d="M19 5 5 19"/></svg>',
    "range": '<svg viewBox="0 0 24 24"><path d="M4 12h16M4 8v8M20 8v8"/><circle cx="12" cy="12" r="2"/></svg>',
    "pin": '<svg viewBox="0 0 24 24"><path d="M12 21s-6.5-6.1-6.5-11a6.5 6.5 0 0 1 13 0c0 4.9-6.5 11-6.5 11z"/>'
    '<circle cx="12" cy="10" r="2.4"/></svg>',
    "flag": '<svg viewBox="0 0 24 24"><path d="M5 21V4M5 4h11l-2 4 2 4H5"/></svg>',
    "heat": '<svg viewBox="0 0 24 24"><path d="M10 14.5V5a2 2 0 0 1 4 0v9.5a4 4 0 1 1-4 0z"/>'
    '<path d="M12 10v7"/></svg>',
}


def inject() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def esc(text: object) -> str:
    return html.escape(str(text))


def masthead(title: str) -> None:
    st.markdown(
        f'<div class="masthead"><div class="brand">{LOGO}<span>Climate<br>Stress Tester</span></div>'
        f'<div class="title">{esc(title)}</div></div>',
        unsafe_allow_html=True,
    )


def panel_header(title: str, aside: str = "") -> None:
    aside_html = f'<span class="aside">{esc(aside)}</span>' if aside else ""
    st.markdown(f'<div class="panel-h"><span>{esc(title)}</span>{aside_html}</div>', unsafe_allow_html=True)


def kpi_rows(rows: list[tuple[str, str, str, str | None]]) -> None:
    """rows: (label, icon key, value, optional note under the pill)."""
    out = []
    for label, icon, value, note in rows:
        out.append(
            f'<div class="kpi"><div class="kpi-label">{esc(label)}</div>'
            f'<div class="kpi-icon">{ICONS[icon]}</div><div class="kpi-pill">{esc(value)}</div>'
            + (f'<div class="kpi-note">{esc(note)}</div>' if note else "")
            + "</div>"
        )
    st.markdown("".join(out), unsafe_allow_html=True)


def ledger(headers: list[str], rows: list[list[str]], numeric: set[int], raw_html: set[int] | None = None) -> None:
    """A ruled table. Cells in ``raw_html`` columns are trusted HTML built by the app; the rest are escaped."""
    raw_html = raw_html or set()
    head = "".join(f'<th class="{"num" if i in numeric else ""}">{esc(h)}</th>' for i, h in enumerate(headers))
    body = "".join(
        "<tr>"
        + "".join(
            f'<td class="{"num" if i in numeric else ""}">{c if i in raw_html else esc(c)}</td>'
            for i, c in enumerate(row)
        )
        + "</tr>"
        for row in rows
    )
    st.markdown(
        f'<table class="ledger"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>', unsafe_allow_html=True
    )


def segmented_bar(parts: list[tuple[str, float, str]]) -> None:
    """parts: (label, share 0..1, colour). Labels go in the ledger beside it, not inside segments."""
    segs = "".join(
        f'<div title="{esc(label)} {share:.0%}" style="flex:{max(share, 0.004)};background:{colour}"></div>'
        for label, share, colour in parts
        if share > 0
    )
    st.markdown(f'<div class="segbar">{segs}</div>', unsafe_allow_html=True)


def swatch(colour: str) -> str:
    return f'<span class="swatch" style="background:{colour}"></span>'


def footer(items: list[tuple[str, str]]) -> None:
    """A ruled colophon at the foot of the page: (key, value) pairs in a row."""
    cells = "".join(f'<div><div class="k">{esc(k)}</div><div class="v">{esc(v)}</div></div>' for k, v in items)
    st.markdown(f'<div class="footer">{cells}</div>', unsafe_allow_html=True)
