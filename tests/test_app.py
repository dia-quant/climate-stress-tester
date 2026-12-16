"""Smoke test: the dashboard runs end to end on the included portfolios without errors.

Uses the committed hazard cache, so it needs no network access.
"""

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

from stresstest.config import REPO_ROOT  # noqa: E402

APP = str(REPO_ROOT / "app" / "streamlit_app.py")


def test_dashboard_renders_without_exceptions():
    at = AppTest.from_file(APP, default_timeout=120).run()
    assert not at.exception, [e.value for e in at.exception]
    labels = [m.label for m in at.metric]
    assert any("Expected annual loss" in label for label in labels)
    assert any("Flagged for review" in label for label in labels)


def test_switching_portfolio_and_metric():
    at = AppTest.from_file(APP, default_timeout=120).run()
    at.sidebar.radio[0].set_value("Global sample (16 fictional assets)").run()
    assert not at.exception, [e.value for e in at.exception]
    metric_radio = next(r for r in at.radio if r.label == "Flood metric")
    metric_radio.set_value("loss_rp100").run()
    assert not at.exception, [e.value for e in at.exception]
    assert any("1-in-100" in m.label for m in at.metric)


def test_what_if_reports_change():
    at = AppTest.from_file(APP, default_timeout=120).run()
    at.sidebar.checkbox[0].check().run()
    assert not at.exception, [e.value for e in at.exception]
    first = at.metric[0]
    assert first.delta is not None and "vs. no what-if" in first.delta
