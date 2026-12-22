"""Nerd mode: the maths behind every figure, organised top down (the pyramid principle).

The answer, lifetime credit loss, sits at the top of a tree; each node rests on the nodes below it, down to the
hazard maths. Content is in ``nerd.json``, shared word for word with the website (site branch,
site/src/lib/nerd.json); live numbers fill its ``{{placeholders}}``.
"""

from __future__ import annotations

import json
import re
from functools import cache
from pathlib import Path

import streamlit as st
import theme

STATE_KEY = "nerd_mode"
_PLACEHOLDER = re.compile(r"\{\{(\w+)\}\}")


@cache
def nodes() -> list[dict]:
    return json.loads((Path(__file__).parent / "nerd.json").read_text(encoding="utf-8"))["nodes"]


def by_id() -> dict[str, dict]:
    return {n["id"]: n for n in nodes()}


def children(node_id: str) -> list[dict]:
    return [n for n in nodes() if n["parent"] == node_id]


def path(node_id: str) -> list[dict]:
    """The node's place in the pyramid: the answer first, the node last."""
    index, out, n = by_id(), [], by_id().get(node_id)
    while n:
        out.insert(0, n)
        n = index.get(n["parent"]) if n["parent"] else None
    return out


def fill(text: str, values: dict[str, str]) -> str:
    return _PLACEHOLDER.sub(lambda m: values.get(m.group(1), "–"), text)


def enabled() -> bool:
    return bool(st.session_state.get(STATE_KEY, False))


def toggle() -> bool:
    """Sidebar switch, mirrored in the URL (?nerd=1) so a nerd-mode link opens in nerd mode."""
    if STATE_KEY not in st.session_state:
        st.session_state[STATE_KEY] = st.query_params.get("nerd") == "1"
    on = st.toggle(
        "Σ Nerd Mode",
        key=STATE_KEY,
        help="Show the formulas, statistics and sources behind every figure, organised top down: the answer "
        "first, then what it rests on.",
    )
    if on:
        st.query_params["nerd"] = "1"
    elif "nerd" in st.query_params:
        del st.query_params["nerd"]
    return on


def _node(node_id: str, values: dict[str, str], trail: bool = True) -> None:
    n = by_id()[node_id]
    if trail and n["parent"]:
        crumbs = " › ".join(
            f"<b>{theme.esc(p['title'])}</b>" if p["id"] == node_id else theme.esc(p["title"]) for p in path(node_id)
        )
        st.markdown(f'<div class="maths-trail">{crumbs}</div>', unsafe_allow_html=True)
    st.markdown(
        f'<div class="maths-title">{theme.esc(n["title"])}</div>'
        f'<div class="maths-answer">{theme.esc(fill(n["answer"], values))}</div>',
        unsafe_allow_html=True,
    )
    st.latex(fill(n["tex"], values))
    for m in n["more"]:
        st.markdown(f'<div class="maths-label">{theme.esc(m["label"])}</div>', unsafe_allow_html=True)
        st.latex(fill(m["tex"], values))
    if n["symbols"] or n["notes"] or n["sources"] or n["code"]:
        with st.expander("Symbols, statistics and sources"):
            lines = [f"- ${s['tex']}$: {s['text']}" for s in n["symbols"]]
            lines += [f"- {fill(t, values)}" for t in n["notes"]]
            if lines:
                st.markdown("\n".join(lines))
            if n["sources"]:
                st.markdown("**Sources**\n\n" + "\n".join(f"- {t}" for t in n["sources"]))
            if n["code"]:
                st.markdown(f"Code: `{n['code']}`")
    kids = children(node_id)
    if kids:
        st.markdown(
            '<div class="maths-label">Rests on: '
            + " · ".join(theme.esc(k["title"]) for k in kids)
            + " (open any step from The Maths, Top Down on the Dashboard)</div>",
            unsafe_allow_html=True,
        )


def block(ids: list[str], values: dict[str, str], key: str) -> None:
    """The maths behind one panel: one step per id, in a dashed box. Nothing unless nerd mode is on."""
    if not enabled():
        return
    with st.container(border=True, key=f"maths-{key}"):
        st.markdown('<div class="maths-kicker">The Maths</div>', unsafe_allow_html=True)
        for i, node_id in enumerate(ids):
            if i:
                st.divider()
            _node(node_id, values)


def tree(values: dict[str, str]) -> None:
    """Nerd mode's map: the whole model as one top-down argument, then the maths for the step picked."""
    root = next(n for n in nodes() if n["parent"] is None)

    def rows(n: dict, level: int) -> str:
        head = (
            f'<div class="maths-row l{min(level, 6)}"><span>{theme.esc(n["title"])}</span>'
            f'<span class="v">{theme.esc(values.get("h_" + n["id"], ""))}</span></div>'
        )
        return head + "".join(rows(k, level + 1) for k in children(n["id"]))

    st.markdown(
        '<div class="note">Read top down: the answer first, then what it rests on. Every figure in this app is one '
        "of these steps; pick a step below for its formulas, live numbers, symbols and sources.</div>"
        f'<div class="maths-tree">{rows(root, 0)}</div>',
        unsafe_allow_html=True,
    )
    order = [n["id"] for n in nodes()]
    depth = {n["id"]: len(path(n["id"])) - 1 for n in nodes()}
    chosen = st.selectbox(
        "Show the maths for",
        order,
        format_func=lambda i: "\u2003" * depth[i] + by_id()[i]["title"],
        key="nerd_pick",
    )
    with st.container(border=True, key="maths-tree-detail"):
        _node(chosen, values)
