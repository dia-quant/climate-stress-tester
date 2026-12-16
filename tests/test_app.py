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
    assert "Numbers at a Glance" in html and "Annual loss (USD)" in html
    assert "Flagged for review" in html and "Most Exposed Assets" in html


def test_switching_portfolio_and_metric():
    at = _run()
    at.sidebar.radio[0].set_value("Global Large Power Plants").run()
    assert not at.exception, [e.value for e in at.exception]
    next(r for r in at.radio if r.label == "Loss Metric").set_value("loss_rp100").run()
    assert not at.exception, [e.value for e in at.exception]
    assert "Event loss (USD)" in _html(at)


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
    at = AppTest.from_file(APP, default_timeout=120).run()
    at.sidebar.radio[0].set_value("Upload Your Own (CSV)").run()
    assert not at.exception, [e.value for e in at.exception]
    assert any(message in e.value for e in at.error), [e.value for e in at.error]
