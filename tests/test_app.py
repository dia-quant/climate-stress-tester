"""Smoke test: the dashboard runs end to end on the included portfolios without errors.

Uses the committed hazard cache, so it needs no network access.
"""

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

from stresstest.config import REPO_ROOT  # noqa: E402

APP = str(REPO_ROOT / "app" / "streamlit_app.py")


def _html(at: AppTest) -> str:
    return "\n".join(m.value for m in at.markdown)


def _run() -> AppTest:
    at = AppTest.from_file(APP, default_timeout=120).run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def test_dashboard_renders_without_exceptions():
    html = _html(_run())
    assert "Numbers at a glance" in html and "Annual loss (USD)" in html
    assert "Flagged for review" in html and "Most exposed assets" in html


def test_switching_portfolio_and_metric():
    at = _run()
    at.sidebar.radio[0].set_value("Global sample (16 fictional assets)").run()
    assert not at.exception, [e.value for e in at.exception]
    next(r for r in at.radio if r.label == "Flood metric").set_value("loss_rp100").run()
    assert not at.exception, [e.value for e in at.exception]
    assert "Event loss (USD)" in _html(at)


def test_what_if_reports_change():
    at = _run()
    at.sidebar.checkbox[0].check().run()
    assert not at.exception, [e.value for e in at.exception]
    assert "vs. no what-if" in _html(at)
