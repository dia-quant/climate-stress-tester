import numpy as np
import pytest

from stresstest import run
from stresstest.damage import get_curve
from stresstest.uncertainty import BANDS


def _flood_total(result, asset, scenario, horizon):
    a = result.assets
    return a[
        (a.asset_id == asset) & (a.hazard == "flood_total") & (a.scenario == scenario) & (a.horizon == horizon)
    ].iloc[0]


def test_baseline_matches_hand_calculation(cache, portfolio):
    result = run(portfolio, cache, ["ssp585"], (2050,))
    # Riverine baseline: 1 m for RP >= 10 -> EAL fraction = damage(1 m) * (P(>=10y) + 0.5 * (1/5 - 1/10))
    frac = get_curve("commercial", "Europe")(1.0)
    expected = 1_000_000 * frac * (0.1 + 0.5 * (0.2 - 0.1))
    row = _flood_total(result, "A", "baseline", "baseline")
    assert row.central == pytest.approx(expected)
    assert row.low == row.central == row.high


def test_bands_are_ordered_and_future_is_worse(cache, portfolio):
    result = run(portfolio, cache, ["ssp245", "ssp585"], (2030, 2080))
    assets = result.assets
    assert (assets.low <= assets.central + 1e-9).all() and (assets.central <= assets.high + 1e-9).all()
    base = _flood_total(result, "B", "baseline", "baseline").central
    future = _flood_total(result, "B", "ssp585", "2080")
    assert future.central > base  # coastal flooding appears and GCM median > baseline


def test_portfolio_totals_sum_assets(cache, portfolio):
    result = run(portfolio, cache, ["ssp585"], (2050,))
    for band in BANDS:
        per_asset = result.assets.query("hazard == 'flood_total' and scenario == 'ssp585'")[band].sum()
        total = result.totals.query("hazard == 'flood_total' and scenario == 'ssp585'")[band].iloc[0]
        assert total == pytest.approx(per_asset)


def test_elevation_above_flood_depth_removes_loss(cache, portfolio):
    raised = portfolio.copy()
    raised["elevation_m"] = 5.0
    result = run(raised, cache, ["ssp585"], (2050,))
    assert result.assets[["low", "central", "high"]].to_numpy().max() == 0


def test_portfolio_protection_overrides_default(cache, portfolio):
    protected = portfolio.copy()
    protected["flood_protection_rp"] = [10_000.0, np.nan, np.nan]
    result = run(protected, cache, ["ssp585"], (2050,))
    prot = result.protection.set_index(["asset_id", "hazard"])
    assert prot.loc[("A", "riverine_flood"), "protection_source"] == "portfolio"
    assert prot.loc[("B", "riverine_flood"), "protection_source"] == "none"
    # 1 m depth at the 1000-year event, protected to 10,000 years: tail only
    frac = get_curve("commercial", "Europe")(1.0)
    assert _flood_total(result, "A", "baseline", "baseline").central == pytest.approx(1_000_000 * frac / 10_000)


def test_nodata_locations_are_dry_and_reported(cache, portfolio):
    result = run(portfolio, cache, ["ssp585"], (2050,))
    assert _flood_total(result, "C", "ssp585", "2050").high == 0
    assert any("Offshore (C)" in w for w in result.warnings)
    assert not any("(A)" in w for w in result.warnings)


def test_no_protection_mode(cache, portfolio):
    result = run(portfolio, cache, ["ssp585"], (2050,), protection="none")
    assert set(result.protection.protection_source) == {"none"}
    with pytest.raises(ValueError):
        run(portfolio, cache, ["ssp585"], (2050,), protection="sandbags")
