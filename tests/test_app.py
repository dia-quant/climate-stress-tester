"""Smoke test: the dashboard runs end to end on the included portfolios without errors.

Uses the committed hazard cache, so it needs no network access.
"""

import re

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

from stresstest.config import REPO_ROOT  # noqa: E402

APP = str(REPO_ROOT / "app" / "streamlit_app.py")


def _html(at: AppTest) -> str:
    return "\n".join(m.value for m in at.markdown)


def _text(at: AppTest) -> str:
    """Visible text of the markdown: tags and the screen-reader copies of term definitions removed."""
    html = re.sub(r'<span class="(?:sr-only|term-def)"[^>]*>.*?</span>(?:</span>)?', "", _html(at), flags=re.S)
    return re.sub(r"<[^>]+>", "", html)


def _app() -> AppTest:
    """The dashboard, skipping the one-page summary a first visit opens with."""
    at = AppTest.from_file(APP, default_timeout=120)
    at.query_params["intro"] = "off"
    return at


def _run() -> AppTest:
    at = _app().run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def test_first_visit_opens_the_summary_before_running():
    at = AppTest.from_file(APP, default_timeout=120).run()
    assert not at.exception, [e.value for e in at.exception]
    html = _html(at)
    assert "One-Page Summary" in html and "Numbers at a Glance" not in html  # stress test waits
    at.run()  # any rerun (the button, X or Esc) closes it and runs the dashboard
    assert not at.exception, [e.value for e in at.exception]
    html = _html(at)
    assert "One-Page Summary" not in html and "Numbers at a Glance" in html


def test_dashboard_renders_without_exceptions():
    at = _run()
    html = _html(at)
    assert "Numbers at a Glance" in html and "Annual loss (USD)" in _text(at)
    assert "Key Findings" in html and 'class="findings"' in html
    assert "Flagged for review" in html and "Most Exposed Assets" in html


def test_link_opens_a_chosen_portfolio():
    at = _app()
    at.query_params["portfolio"] = "india"
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.sidebar.radio[0].value == "India Thermal Power Fleet"
    unknown = _app()
    unknown.query_params["portfolio"] = "nowhere"
    unknown.run()
    assert unknown.sidebar.radio[0].value == "Global Large Power Plants"


def test_switching_portfolio_and_metric():
    at = _run()
    at.sidebar.radio[0].set_value("Global Large Power Plants").run()
    assert not at.exception, [e.value for e in at.exception]
    next(r for r in at.radio if r.label == "Loss Metric").set_value("loss_rp100").run()
    assert not at.exception, [e.value for e in at.exception]
    assert "Event loss (USD)" in _text(at)


def test_what_if_reports_change():
    at = _run()
    at.sidebar.checkbox[0].check().run()
    assert not at.exception, [e.value for e in at.exception]
    assert "vs. No Adaptation" in _html(at)


@pytest.mark.parametrize(
    "data, message",
    [
        (b"asset_id,name,lat\nX,Bad,10\n", "Missing required column"),
        (b"asset_id,lat,lon,value,asset_type\nX,999,10,1000,Office\n", "lat must be in"),
        (b"\xff\xfe\x00garbage", "not a UTF-8 text CSV"),
    ],
)
def test_broken_upload_shows_an_error_not_a_crash(monkeypatch, data, message):
    import streamlit as st

    class Upload:
        def getvalue(self):
            return data

    monkeypatch.setattr(st, "file_uploader", lambda *a, **k: Upload())
    at = _app().run()
    at.sidebar.radio[0].set_value("Upload Your Own (CSV)").run()
    assert not at.exception, [e.value for e in at.exception]
    assert any(message in e.value for e in at.error), [e.value for e in at.error]


def test_nerd_mode_shows_the_maths_on_every_tab():
    at = _app()
    at.query_params["nerd"] = "1"
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    html = _html(at)
    assert "The Maths, Top Down" in html and "maths-tree" in html
    assert len(at.latex) > 40  # every panel's formulas render
    assert "{{" not in html  # every placeholder is filled
