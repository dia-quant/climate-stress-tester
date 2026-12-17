import numpy as np
import pandas as pd
import pytest

from stresstest import run
from stresstest.damage import get_curve
from stresstest.engine import MEMBER_KEYS, review_flags
from stresstest.uncertainty import BANDS


def _pick(table, asset, scenario, horizon, metric="eal", hazard="total"):
    sel = table[
        (table.asset_id == asset)
        & (table.hazard == hazard)
        & (table.scenario == scenario)
        & (table.horizon == horizon)
        & (table.metric == metric)
    ]
    return sel.iloc[0]


def test_baseline_matches_hand_calculation(cache, portfolio):
    result = run(portfolio, cache, ["ssp585"], (2050,))
    # Riverine baseline: 1 m for RP >= 10 -> EAL fraction = damage(1 m) * (P(>=10y) + 0.5 * (1/5 - 1/10))
    frac = get_curve("commercial", "Europe")(1.0)
    row = _pick(result.assets, "A", "baseline", "baseline")
    assert row.central == pytest.approx(1_000_000 * frac * (0.1 + 0.5 * (0.2 - 0.1)))
    assert row.low == row.central == row.high
    # Tail metric: the 1-in-100 year flood is 1 m deep
    assert _pick(result.assets, "A", "baseline", "baseline", "loss_rp100").central == pytest.approx(1_000_000 * frac)


def test_bands_are_ordered_and_future_is_worse(cache, portfolio):
    result = run(portfolio, cache, ["ssp245", "ssp585"], (2030, 2080))
    a = result.assets
    assert (a.low <= a.central + 1e-9).all() and (a.central <= a.high + 1e-9).all()
    assert (a.combined_low <= a.central + 1e-9).all() and (a.central <= a.combined_high + 1e-9).all()
    base = _pick(a, "B", "baseline", "baseline").central
    assert _pick(a, "B", "ssp585", "2080").central > base


def test_always_includes_anchor_horizon(cache, portfolio):
    result = run(portfolio, cache, ["ssp585"], (2080,))
    assert set(result.assets.horizon) == {"baseline", "2030", "2080"}


def test_portfolio_totals_sum_assets(cache, portfolio):
    result = run(portfolio, cache, ["ssp585"], (2050,))
    q = "hazard == 'total' and scenario == 'ssp585' and horizon == '2050' and metric == 'eal'"
    for band in BANDS:
        assert result.totals.query(q)[band].iloc[0] == pytest.approx(result.assets.query(q)[band].sum())


def test_source_breakdown(cache, portfolio):
    portfolio.loc[portfolio.asset_id == "B", "region"] = "Asia"  # Asian curves publish a spread
    result = run(portfolio, cache, ["ssp585"], (2050,))
    s = result.sources.query("scenario == 'ssp585' and horizon == '2050' and metric == 'eal'").set_index("source")
    assert set(s.index) == {"climate", "vulnerability", "protection", "combined"}
    assert s.loc["combined", "width"] >= s.drop("combined")["width"].max() - 1e-9
    assert s.loc["vulnerability", "width"] > 0


def test_structure_share_scales_losses(cache, portfolio):
    half = portfolio.copy()
    half["structure_share"] = 0.5
    full = run(portfolio, cache, ["ssp585"], (2050,)).assets
    halved = run(half, cache, ["ssp585"], (2050,)).assets
    np.testing.assert_allclose(halved.central.to_numpy(), 0.5 * full.central.to_numpy())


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
    frac = get_curve("commercial", "Europe")(1.0)
    assert _pick(result.assets, "A", "baseline", "baseline").central == pytest.approx(1_000_000 * frac / 10_000)
    assert _pick(result.assets, "A", "baseline", "baseline", "loss_rp100").central == 0


def test_nodata_locations_are_dry_and_reported(cache, portfolio):
    result = run(portfolio, cache, ["ssp585"], (2050,), snap_to_land_cells=False)
    assert _pick(result.assets, "C", "ssp585", "2050").high == 0
    assert any("Offshore (C)" in w for w in result.warnings)
    assert not any("(A)" in w for w in result.warnings)


def test_water_cells_snap_to_nearest_land(cache, portfolio):
    from stresstest.engine import GRID_DEG

    result = run(portfolio, cache, ["ssp585"], (2050,))
    snaps = result.snapped.set_index(["asset_id", "hazard"])
    # The offshore point (on a water cell) is read one cell away for both flood types; others stay put.
    assert set(snaps.index.get_level_values("asset_id")) == {"C"}
    assert (snaps["km"] < 1.0).all() and (snaps["lat"].abs() >= GRID_DEG - 1e-9).all()
    assert any("nearest land cell" in w for w in result.warnings)
    assert not any("no riverine flood data" in w and "(C)" in w for w in result.warnings)
    # Snapped depths are real data now: never the -9999 no-data code.
    d = result.depths[result.depths["asset_id"] == "C"].select_dtypes("number")
    assert (d.fillna(0).to_numpy() > -9000).all()


def test_protection_modes(cache, portfolio):
    result = run(portfolio, cache, ["ssp585"], (2050,), protection="none")
    assert set(result.protection.protection_source) == {"none"}
    with pytest.raises(ValueError):
        run(portfolio, cache, ["ssp585"], (2050,), protection="sandbags")


def test_review_flags():
    rp_cols = [2.0, 5.0, 10.0, 25.0, 50.0, 100.0, 250.0, 500.0, 1000.0]
    depths = pd.DataFrame(
        [
            ["A", "coastal_flood", "baseline", "baseline", "hist", *[0.5] * 9],  # wet every 2 years
            ["B", "coastal_flood", "baseline", "baseline", "hist", *[0.5] * 9],  # wet, but defended
            ["C", "coastal_flood", "baseline", "baseline", "hist", *[0.5] * 9],  # wet, but raised 1 m
        ],
        columns=[*MEMBER_KEYS, *rp_cols],
    )
    members = depths[MEMBER_KEYS].assign(protection_rp=[np.nan, 100.0, np.nan])
    portfolio = pd.DataFrame({"asset_id": list("ABC"), "name": list("ABC"), "elevation_m": [0.0, 0.0, 1.0]})
    assets = pd.DataFrame(
        {"asset_id": list("ABC"), "hazard": "total", "metric": "eal", "central_pct": [1.0, 12.0, 0.0]}
    )
    review = review_flags(depths, members, assets, portfolio)
    assert review.asset_id.tolist() == ["A", "B"]
    assert "chronic" in review.reason.iloc[0] and "12.0%" in review.reason.iloc[1]
