"""Editorial "report" styling: cream paper, black-ruled panels, letter-spaced caps.

All custom CSS lives here. Panels are ``st.container(border=True, key="panel-…")``;
Streamlit turns the key into a ``st-key-panel-…`` class, which is a stable hook
(unlike its internal data-testid names).
"""

from __future__ import annotations

import html
import re

import streamlit as st
from glossary import TERMS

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
# Validated as a set on PAPER; never shares a chart with the scenario pair.
HAZARD_COLOURS = {"coastal_flood": "#35609a", "riverine_flood": "#6f9e3a", "cyclone_wind": "#8e4f9e"}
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
  display: flex; justify-content: space-between; align-items: baseline; flex-wrap: wrap; gap: 4px 20px;
}}
.panel-h > span:first-child {{ white-space: nowrap; }}
/* Side note: right-aligned; drops to its own line rather than crowding the title */
.panel-h .aside {{ font-weight: 500; color: var(--ink2); letter-spacing: .08em; margin-left: auto; text-align: right; }}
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
/* Flagged assets: red text, no symbols */
.ledger tr.flagged td, .matrix td.flagged, .flagged-text {{ color: {CRITICAL} !important; }}
.ledger tr.flagged td:first-child, .matrix td.flagged {{ font-weight: 600; }}
/* Segmented bar */
.segbar {{ display: flex; height: 26px; gap: 2px; margin: 4px 0 6px 0; }}
.segbar div {{ height: 100%; }}
.segbar div:first-child {{ border-radius: 4px 0 0 4px; }}
.segbar div:last-child {{ border-radius: 0 4px 4px 0; }}
/* Web map: sea colour behind the canvas, square corners */
[data-testid="stDeckGlJsonChart"] {{ background: #d4e3d7; border-radius: 0; }}
/* Asset ledgers: long names cut with an ellipsis (full name on hover) so row height stays fixed */
.ledger td.num {{ white-space: nowrap; }}
.ledger.tight td:first-child {{ width: 100%; max-width: 0; white-space: nowrap; overflow: hidden;
  text-overflow: ellipsis; }}
.ledger.tight td:not(:first-child), .ledger.tight th:not(:first-child) {{ white-space: nowrap; }}
/* Inline definitions: a dotted term shows its definition on hover or keyboard focus. Screen readers get the
   definition from a visually hidden copy, so the pop-up itself is hidden from them. */
.term {{ position: relative; border-bottom: 1px dotted currentColor; cursor: help; text-transform: inherit; }}
.term:focus-visible {{ outline: 2px solid var(--ink); outline-offset: 2px; }}
.term-def {{ display: none; position: absolute; left: 0; top: calc(100% + 6px); z-index: 60; width: max-content;
  max-width: min(270px, 78vw); padding: 9px 11px; background: var(--ink); color: var(--paper); border-radius: 8px;
  font-family: system-ui, sans-serif; font-size: 12px; font-weight: 400; line-height: 1.45; letter-spacing: normal;
  text-transform: none; text-align: left; white-space: normal; box-shadow: 0 8px 24px rgba(0,0,0,.18); }}
.term-def b {{ display: block; font-weight: 600; margin-bottom: 2px; }}
.term:hover .term-def, .term:focus .term-def {{ display: block; }}
.kpi-label .term-def, .t-k .term-def {{ text-align: left; }}
.kpi-label .term-def {{ left: auto; right: 0; }}
.sr-only {{ position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }}
/* Nerd mode: maths boxes and the top-down map */
[class*="st-key-maths-"] {{ border: 1.5px dashed var(--rule) !important; border-radius: 0 !important;
  background: rgba(0,0,0,.02); }}
.maths-kicker {{ font-family: 'Space Grotesk', system-ui, sans-serif; font-weight: 600; font-size: 11px;
  letter-spacing: .12em; text-transform: uppercase; color: var(--ink2); }}
.maths-trail {{ font-size: 11.5px; color: var(--ink2); line-height: 1.5; }}
.maths-trail b {{ color: var(--ink); }}
.maths-title {{ font-family: 'Space Grotesk', system-ui, sans-serif; font-weight: 600; font-size: 15px;
  margin: 4px 0 2px 0; }}
.maths-answer {{ font-size: 13.5px; line-height: 1.6; color: var(--ink); }}
.maths-label {{ font-size: 12px; color: var(--ink2); margin-top: 2px; }}
[class*="st-key-maths-"] [data-testid="stMarkdownContainer"] .katex-display {{ overflow-x: auto; overflow-y: hidden;
  padding: 2px 0; margin: 4px 0; }}
[class*="st-key-maths-"] .katex-display > .katex {{ font-size: 1.02em; }}
.maths-tree {{ border: 1px solid var(--hair); padding: 6px 0; margin: 10px 0 12px 0; }}
.maths-row {{ display: flex; justify-content: space-between; gap: 12px; font-size: 13px; padding: 3px 12px; }}
.maths-row .v {{ color: var(--ink2); white-space: nowrap; font-size: 12px; }}
.maths-row.l0 {{ font-weight: 700; font-size: 14px; }}
.maths-row.l1 {{ padding-left: 28px; }} .maths-row.l2 {{ padding-left: 44px; }} .maths-row.l3 {{ padding-left: 60px; }}
.maths-row.l4 {{ padding-left: 76px; }} .maths-row.l5 {{ padding-left: 92px; }} .maths-row.l6 {{ padding-left: 108px; }}
@media (max-width: 640px) {{ .maths-row .v {{ display: none; }} .maths-row {{ padding-right: 6px; }} }}
/* Key findings */
ol.findings {{ margin: 0; padding: 0; list-style: none; counter-reset: f; display: grid; gap: 14px; }}
ol.findings li {{ counter-increment: f; position: relative; padding-left: 34px; font-size: 13.5px; line-height: 1.6;
  color: var(--ink2); }}
ol.findings li::before {{ content: counter(f); position: absolute; left: 0; top: 2px; width: 22px; height: 22px;
  border-radius: 50%; display: grid; place-items: center; font-size: 12px; font-weight: 600; background: var(--ink);
  color: var(--paper); }}
ol.findings strong {{ display: block; color: var(--ink); font-family: 'Space Grotesk', system-ui, sans-serif;
  font-size: 15px; font-weight: 600; line-height: 1.4; margin-bottom: 2px; }}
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
/* Glance panels: spread rows over the full panel height (no dead space at the bottom) */
[data-testid="stElementContainer"]:has(.kpi-stack), [data-testid="stElementContainer"]:has(.kpi-stack) > div,
[data-testid="stMarkdown"]:has(.kpi-stack) > div, [data-testid="stMarkdownContainer"]:has(.kpi-stack) {{
  height: 100%; width: 100%; }}
[data-testid="stElementContainer"]:has(.kpi-stack) {{ flex: 1 1 auto; }}
.kpi-stack {{ height: 100%; display: flex; flex-direction: column; justify-content: space-evenly; }}
.kpi-stack .kpi {{ margin: 0; }}
/* Status: colour + text label, never colour alone */
.chip {{ display: inline-flex; align-items: center; gap: 6px; padding: 3px 10px; border-radius: 999px;
  font-size: 12px; font-weight: 600; white-space: nowrap; border: 1px solid transparent; }}
.s-critical {{ background: rgba(220,60,61,.16); color: #8f1f20; border-color: rgba(220,60,61,.45); }}
.s-warning {{ background: rgba(241,138,89,.18); color: #7a3a14; border-color: rgba(241,138,89,.5); }}
.s-info {{ background: rgba(95,91,83,.10); color: var(--ink2); border-color: rgba(95,91,83,.25); }}
.s-ok {{ background: rgba(10,172,35,.10); color: #1d5e27; border-color: rgba(10,172,35,.3); }}
/* Check matrix */
table.matrix {{ width: 100%; border-collapse: separate !important; border-spacing: 3px; font-size: 12px;
  border: none !important; table-layout: fixed; }}
.matrix th, .matrix td {{ border: none !important; }}
.matrix th {{ font-family: 'Space Grotesk', system-ui, sans-serif; font-weight: 600; font-size: 11px;
  letter-spacing: .05em; text-transform: uppercase; text-align: center; padding: 0 4px 8px 4px !important;
  word-break: keep-all; overflow-wrap: normal; hyphens: none;
  vertical-align: bottom; background: transparent !important; }}
.matrix th:first-child {{ text-align: left; width: 22%; }}
.matrix td {{ text-align: center; padding: 7px 4px !important; white-space: nowrap; overflow: hidden;
  text-overflow: ellipsis; }}
.matrix td:first-child {{ text-align: left; font-weight: 500; background: transparent !important; }}
.matrix td.s-ok {{ color: #1d5e27; }}
.matrix tr {{ background: transparent !important; }}
.legend-row {{ display: flex; flex-wrap: wrap; gap: 8px; margin: 4px 0 12px 0; }}
/* Heat-map table */
table.heat {{ width: 100%; border-collapse: separate !important; border-spacing: 3px; border: none !important; }}
.heat th, .heat td {{ border: none !important; }}
.heat th {{ font-family: 'Space Grotesk', system-ui, sans-serif; font-weight: 600; font-size: 11px;
  letter-spacing: .1em; text-transform: uppercase; padding: 0 6px 8px 6px !important; text-align: center;
  background: transparent !important; }}
.heat td {{ text-align: center; padding: 12px 6px !important; font-size: 15px; font-variant-numeric: tabular-nums; }}
.heat td.rowh {{ text-align: right; font-size: 12px; font-weight: 600; letter-spacing: .06em;
  text-transform: uppercase; background: transparent !important;
  font-family: 'Space Grotesk', system-ui, sans-serif; }}
.heat tr {{ background: transparent !important; }}
.migration td {{ height: 38px; padding: 6px 2px !important; font-size: 14px; }}
.migration th {{ white-space: nowrap; letter-spacing: .04em; padding: 0 2px 8px 2px !important; }}
.migration th.corner, .migration td.rowh {{ width: 44px; padding-right: 8px !important; white-space: nowrap;
  letter-spacing: .04em; }}
.migration th.corner {{ width: 52px; }}
table.migration {{ table-layout: fixed; }}
/* Callout and tiles */
.callout {{ border-left: 4px solid {CRITICAL}; background: rgba(220,60,61,.06); padding: 14px 18px;
  margin: 4px 0 14px 0; }}
.callout.calm {{ border-left-color: var(--ink2); background: rgba(95,91,83,.06); }}
.callout h4 {{ font-family: 'Space Grotesk', system-ui, sans-serif; font-size: 15px; margin: 0 0 8px 0; }}
.callout ul {{ margin: 0 0 6px 18px; padding: 0; font-size: 13px; line-height: 1.55; }}
.callout .act {{ font-family: 'Space Grotesk', system-ui, sans-serif; font-weight: 600; font-size: 11px;
  letter-spacing: .1em; text-transform: uppercase; margin: 10px 0 4px 0; }}
.tiles {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); column-gap: 12px;
  row-gap: 12px; margin: 0 0 16px 0; }}
/* Each tile spans three rows of the parent grid (label, value, note) through a subgrid, so values line up
   across a row however many lines each label wraps to. */
.tile {{ border: 1.5px solid var(--rule); padding: 12px 14px; display: grid; grid-row: span 3;
  grid-template-rows: subgrid; row-gap: 0; align-content: start; min-width: 0; }}
.tile .t-k {{ font-family: 'Space Grotesk', system-ui, sans-serif; font-weight: 600; font-size: 11px;
  letter-spacing: .12em; text-transform: uppercase; line-height: 1.35; align-self: start; }}
/* The value scales with the tile's width (container units on a wrapper: container-type on the tile itself
   would switch off the subgrid), so it never wraps or spills over the border. */
.tile .t-vw {{ container-type: inline-size; align-self: end; min-width: 0; }}
.tile .t-v {{ font-family: 'Space Grotesk', system-ui, sans-serif; font-size: var(--tv-size, 26px);
  font-weight: 500; margin: 8px 0 4px 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  line-height: 1.15; }}
.tile .t-n {{ font-size: 12px; color: var(--ink2); align-self: start; }}
.tile.alert {{ border-color: {CRITICAL}; }}
.tile.alert .t-v {{ color: {CRITICAL}; }}
.bar-cell {{ display: flex; align-items: center; gap: 8px; white-space: nowrap; }}
.bar-cell .bar {{ height: 10px; background: var(--ink); border-radius: 0 3px 3px 0; flex: 0 1 auto; min-width: 2px; }}
.nb {{ white-space: nowrap; }}
/* Running text inside panels (Basis, Reading These Numbers): one size with the rest of the panel copy */
div[class*="st-key-panel"] [data-testid="stMarkdownContainer"] > p,
div[class*="st-key-panel"] [data-testid="stMarkdownContainer"] > ul > li,
div[class*="st-key-panel"] [data-testid="stMarkdownContainer"] > ol > li {{ font-size: 13.5px; line-height: 1.55; }}
div[class*="st-key-panel"] [data-testid="stMarkdownContainer"] > ul > li {{ margin-bottom: 4px; }}
/* Tables wider than the panel scroll sideways inside it, never past its border. The shadows at the
   edges show there is more to see (they ride on the scroll position). */
.hscroll {{ overflow-x: auto; max-width: 100%; -webkit-overflow-scrolling: touch;
  background: linear-gradient(to right, var(--paper) 30%, rgba(244,241,234,0)) left / 24px 100% no-repeat local,
    linear-gradient(to left, var(--paper) 30%, rgba(244,241,234,0)) right / 24px 100% no-repeat local,
    radial-gradient(farthest-side at 0 50%, rgba(27,27,27,.16), transparent) left / 10px 100% no-repeat scroll,
    radial-gradient(farthest-side at 100% 50%, rgba(27,27,27,.16), transparent) right / 10px 100% no-repeat scroll; }}
.hscroll > table {{ background: transparent; }}
/* The check matrix needs room for its eight columns and their labels; below that width it scrolls. */
table.matrix {{ min-width: 1040px; }}
.matrix td:first-child {{ white-space: normal; overflow-wrap: anywhere; line-height: 1.3; }}
/* Code blocks (Method tab) scroll rather than overrun */
[data-testid="stMarkdownContainer"] pre {{ overflow-x: auto; max-width: 100%; }}

/* ---------- Tablet: footer in two columns ---------- */
@media (max-width: 1000px) {{
  .footer {{ grid-template-columns: repeat(2, minmax(0, 1fr)); row-gap: 16px; }}
}}

/* ---------- Phone (Streamlit stacks columns below 640px) ---------- */
@media (max-width: 640px) {{
  .block-container {{ padding-top: 4rem; padding-left: 1rem; padding-right: 1rem; }}
  div[class*="st-key-panel"] {{ padding: 14px 14px 16px 14px !important; }}
  .masthead {{ flex-direction: column; align-items: flex-start; gap: 10px; }}
  .masthead .title {{ font-size: 14px; letter-spacing: .1em; }}
  .panel-h {{ font-size: 12px; letter-spacing: .12em; }}
  .panel-h .aside {{ letter-spacing: .06em; }}
  .footer {{ grid-template-columns: minmax(0, 1fr); row-gap: 12px; }}
  .tiles {{ grid-template-columns: repeat(2, minmax(0, 1fr)); column-gap: 10px; row-gap: 10px; }}
  .tile {{ padding: 10px 12px; }}
  .tile .t-k {{ font-size: 10.5px; letter-spacing: .1em; }}
  /* Glance panel: stacked columns have no sibling to match, so let it take its natural height */
  [data-testid="stElementContainer"]:has(.kpi-stack), [data-testid="stElementContainer"]:has(.kpi-stack) > div,
  [data-testid="stMarkdown"]:has(.kpi-stack) > div, [data-testid="stMarkdownContainer"]:has(.kpi-stack),
  .kpi-stack {{ height: auto; }}
  .kpi-stack {{ gap: 14px; }}
  .kpi {{ grid-template-columns: minmax(0, 1fr) 26px minmax(0, 1.35fr); gap: 10px; }}
  .kpi-label {{ font-size: 11px; letter-spacing: .1em; }}
  .kpi-icon svg {{ width: 26px; height: 26px; }}
  .kpi-pill {{ font-size: 20px; padding: 8px; }}
  .kpi-note {{ margin-top: -6px; }}
  /* Heat tables (sensitivity, loss by horizon): compact enough to fit four columns on a phone */
  .heat th {{ font-size: 9.5px; letter-spacing: .04em; padding: 0 2px 6px 2px !important; }}
  .heat td {{ font-size: 13px; padding: 10px 2px !important; }}
  /* Row labels break between words only; the column is wide enough for the longest word */
  .heat td.rowh {{ font-size: 10px; letter-spacing: .03em; padding-right: 6px !important; min-width: 84px;
    overflow-wrap: normal; word-break: normal; hyphens: none; }}
  .migration td.rowh {{ min-width: 0; }}
  .migration td {{ height: 32px; font-size: 13px; }}
  /* Wide ledgers keep readable columns and scroll inside their panel */
  table.ledger.wide {{ min-width: 560px; }}
  table.ledger.wide.tight td:first-child {{ min-width: 110px; }}
  .ledger td, .ledger th {{ padding-right: 10px !important; }}
  .callout {{ padding: 12px 14px; }}
  [data-testid="stMarkdownContainer"] pre, [data-testid="stMarkdownContainer"] pre code {{ font-size: 10.5px; }}
}}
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


_JOINED = re.compile(r"[\w.≈°]+(?:[-–→][\w.≈°]+)+")  # SSP5-8.5, 1-in-100, 2025–2045


_MARK = re.compile(r"\[\[([^|\]]+)(?:\|([^\]]+))?\]\]")


def term(key: str, shown: str | None = None) -> str:
    """HTML for a term with its definition on hover or focus (see glossary.TERMS)."""
    t = TERMS[key]
    word = esc(shown or t["term"])
    return (
        f'<span class="term" tabindex="0">{word}<span class="sr-only"> ({esc(t["def"])})</span>'
        f'<span class="term-def" aria-hidden="true"><b>{esc(t["term"])}</b>{esc(t["def"])}</span></span>'
    )


def rich(text: object) -> str:
    """Escape ``text`` and turn [[key|shown]] or [[key]] markers into terms with definitions."""
    out, last = [], 0
    raw = str(text)
    for m in _MARK.finditer(raw):
        out.append(nobreak(raw[last : m.start()]))
        out.append(term(m.group(1), m.group(2)))
        last = m.end()
    out.append(nobreak(raw[last:]))
    return "".join(out)


def nobreak(text: object) -> str:
    """Escape ``text`` and keep hyphen-joined terms such as SSP5-8.5 or 1-in-100 on one line."""
    return _JOINED.sub(lambda m: f'<span class="nb">{m.group(0)}</span>', esc(text))


def masthead(title: str) -> None:
    st.markdown(
        f'<div class="masthead"><div class="brand">{LOGO}<span>Climate<br>Stress Tester</span></div>'
        f'<div class="title">{nobreak(title)}</div></div>',
        unsafe_allow_html=True,
    )


def panel_header(title: str, aside: str = "") -> None:
    aside_html = f'<span class="aside">{nobreak(aside)}</span>' if aside else ""
    st.markdown(f'<div class="panel-h"><span>{esc(title)}</span>{aside_html}</div>', unsafe_allow_html=True)


def kpi_rows(rows: list[tuple[str, str, str, str | None]]) -> None:
    """rows: (label, icon key, value, optional note under the pill)."""
    out = []
    for label, icon, value, note in rows:
        out.append(
            f'<div class="kpi"><div class="kpi-label">{rich(label)}</div>'
            f'<div class="kpi-icon">{ICONS[icon]}</div><div class="kpi-pill">{esc(value)}</div>'
            + (f'<div class="kpi-note">{rich(note)}</div>' if note else "")
            + "</div>"
        )
    st.markdown(f'<div class="kpi-stack">{"".join(out)}</div>', unsafe_allow_html=True)


def ledger(
    headers: list[str],
    rows: list[list[str]],
    numeric: set[int],
    raw_html: set[int] | None = None,
    flagged_rows: set[int] | None = None,
    tight: bool = False,
) -> None:
    """A ruled table. Cells in ``raw_html`` columns are trusted HTML built by the app; the rest are escaped.

    Rows whose index is in ``flagged_rows`` are set in red (flagged assets).
    """
    raw_html = raw_html or set()
    flagged_rows = flagged_rows or set()
    head = "".join(f'<th class="{"num" if i in numeric else ""}">{rich(h)}</th>' for i, h in enumerate(headers))
    body = "".join(
        f'<tr class="{"flagged" if n in flagged_rows else ""}">'
        + "".join(
            f'<td class="{"num" if i in numeric else ""}">{c if i in raw_html else esc(c)}</td>'
            for i, c in enumerate(row)
        )
        + "</tr>"
        for n, row in enumerate(rows)
    )
    cls = "ledger" + (" tight" if tight else "") + (" wide" if len(headers) > 4 else "")
    st.markdown(
        f'<div class="hscroll"><table class="{cls}"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>',
        unsafe_allow_html=True,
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
    cells = "".join(f'<div><div class="k">{esc(k)}</div><div class="v">{nobreak(v)}</div></div>' for k, v in items)
    st.markdown(f'<div class="footer">{cells}</div>', unsafe_allow_html=True)


STATUS_WORD = {"critical": "Critical", "warning": "Review", "info": "Note", "ok": "Pass"}


def chip(status: str, label: str | None = None) -> str:
    """A tinted status pill carrying a text label (no symbols)."""
    text = esc(label if label is not None else STATUS_WORD[status])
    return f'<span class="chip s-{status}">{text}</span>'


def matrix(columns: list[tuple[str, str]], rows: list[dict], flagged: set[str] | None = None) -> None:
    """Status grid. ``columns``: (key, title); each row: {'asset_id', 'name', '<key>_status', '<key>_label'}.

    Cells are tinted by status and carry a text label; flagged assets' names are set in red.
    """
    flagged = flagged or set()
    head = "<th>Asset</th>" + "".join(f'<th title="{esc(k)}">{esc(t)}</th>' for k, t in columns)
    body = ""
    for r in rows:
        cells = "".join(
            f'<td class="s-{r[f"{k}_status"]}" title="{esc(r[f"{k}_label"])}">{esc(r[f"{k}_label"])}</td>'
            for k, _ in columns
        )
        name_cls = ' class="flagged"' if r.get("asset_id") in flagged else ""
        body += f"<tr><td{name_cls}>{esc(r['name'])}</td>{cells}</tr>"
    st.markdown(
        f'<div class="hscroll"><table class="matrix"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>',
        unsafe_allow_html=True,
    )


def heat_table(
    row_labels: list[str],
    col_labels: list[str],
    values: list[list[float]],
    fmt: str = "{:.2f}%",
    scale: str = "row",
) -> None:
    """Values shaded on the grey ramp (darker = larger).

    ``scale="row"``: each row is scaled to its own maximum, so the trend across columns shows even when rows
    differ in size. ``scale="table"``: one scale for the whole table, so every cell is comparable.
    """
    head = "<th></th>" + "".join(f"<th>{nobreak(c)}</th>" for c in col_labels)
    body = ""
    for label, row in zip(row_labels, values):
        finite = [v for v in (row if scale == "row" else [x for r in values for x in r]) if v == v]
        top = max(finite) if finite and max(finite) > 0 else 1.0
        cells = ""
        for v in row:
            if v != v:  # NaN
                cells += '<td style="color:#a8a294">–</td>'
                continue
            i = min(int(v / top * (len(GREY_RAMP) - 1) + 0.5), len(GREY_RAMP) - 1) if v > 0 else -1
            bg = GREY_RAMP[i] if i >= 0 else PAPER_2
            ink = PAPER if i >= 3 else INK
            cells += f'<td style="background:{bg};color:{ink}">{esc(fmt.format(v))}</td>'
        body += f'<tr><td class="rowh">{esc(label)}</td>{cells}</tr>'
    st.markdown(
        f'<div class="hscroll"><table class="heat"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>',
        unsafe_allow_html=True,
    )


def callout(title: str, points: list[str], actions: list[str], calm: bool = False) -> None:
    pts = "".join(f"<li>{esc(p)}</li>" for p in points)
    acts = "".join(f"<li>{esc(a)}</li>" for a in actions)
    st.markdown(
        f'<div class="callout{" calm" if calm else ""}"><h4>{esc(title)}</h4><ul>{pts}</ul>'
        + (f'<div class="act">What Would Firm This Up</div><ul>{acts}</ul>' if acts else "")
        + "</div>",
        unsafe_allow_html=True,
    )


TILE_CHARS = 9  # "USD 147bn": the typical longest tile value


def tiles(items: list[tuple[str, str, str, bool]]) -> None:
    """items: (key, value, note, alert)."""
    # Value size: the largest (up to 26px) at which the set's longest value fits its tile. Sets are sized as
    # if that value had at least TILE_CHARS characters, so tiles of the same width show their numbers at the
    # same size across the whole site; only a set with an unusually long value comes out smaller.
    longest = max([TILE_CHARS, *(len(str(v)) for _, v, _, _ in items)])
    size = f"min(26px, calc(100cqi / {0.62 * longest:.2f}))"
    cells = "".join(
        f'<div class="tile{" alert" if alert else ""}"><div class="t-k">{rich(k)}</div>'
        f'<div class="t-vw"><div class="t-v">{esc(v)}</div></div><div class="t-n">{rich(n)}</div></div>'
        for k, v, n, alert in items
    )
    st.markdown(f'<div class="tiles" style="--tv-size: {size}">{cells}</div>', unsafe_allow_html=True)


def migration_matrix(table) -> None:
    """Rating migration: rows = grade today, columns = grade in the scenario, cells = loan counts.

    Diagonal (no change) in grey, downgrades (right of the diagonal) in red, upgrades in green;
    shade strength follows the count. Zero cells are left blank.
    """
    grades = list(table.columns)
    top = max(int(table.values.max()), 1)
    head = '<th class="corner"></th>' + "".join(f"<th>{esc(g)}</th>" for g in grades)
    body = ""
    for i, row_grade in enumerate(table.index):
        cells = ""
        for j, _ in enumerate(grades):
            n = int(table.iat[i, j])
            if n == 0:
                cells += "<td></td>"
                continue
            strength = 0.18 + 0.62 * (n / top) ** 0.5
            rgb = "95,91,83" if i == j else ("220,60,61" if j > i else "10,172,35")
            ink = PAPER if strength > 0.55 else INK
            cells += f'<td style="background:rgba({rgb},{strength:.2f});color:{ink}">{n}</td>'
        body += f'<tr><td class="rowh">{esc(row_grade)}</td>{cells}</tr>'
    st.markdown(
        f'<table class="heat migration"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>',
        unsafe_allow_html=True,
    )
