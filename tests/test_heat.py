import numpy as np
import pandas as pd
import pytest

from stresstest import run, validate
from stresstest.hazards.heat import heat_members
from stresstest.heat import run_heat


@pytest.fixture
def heat_portfolio():
    return validate(
        pd.DataFrame(
            {
                "asset_id": ["F", "O", "H"],
                "lat": [28.6, 19.0, 13.0],
                "lon": [77.2, 72.8, 80.2],
                "value": [3_000_000, 1_000_000, 500_000],
                "asset_type": ["industrial", "commercial", "residential"],
                "annual_labour_cost": [200_000, np.nan, np.nan],
                "annual_cooling_cost": [np.nan, 50_000, np.nan],
            }
        )
    )


def _pick(table, asset, scenario, horizon, metric):
    return table[
        (table.asset_id == asset) & (table.scenario == scenario) & (table.horizon == horizon) & (table.metric == metric)
    ].iloc[0]


def test_default_work_intensity(heat_portfolio):
    assert heat_portfolio.work_intensity.tolist() == ["medium", "low", None]
    override = validate(heat_portfolio.assign(work_intensity=["high", "none", ""]))
    assert override.work_intensity.tolist() == ["high", None, None]


def test_members_cover_available_horizons():
    members = heat_members({"medium"}, ["ssp585"], (2030, 2050, 2080))
    work = {(m.scenario, m.horizon) for m in members if m.hazard.startswith("heat_work_loss")}
    cool = {(m.scenario, m.horizon) for m in members if m.hazard == "heat_cooling_degree_days"}
    assert ("ssp585", "2080") not in work  # work-loss data stops at 2050
    assert ("ssp585", "2080") in cool
    assert ("baseline", "baseline") in work and ("baseline", "baseline") in cool


def test_model_bias_cancels_in_changes(cache, heat_portfolio):
    heat = run_heat(heat_portfolio, cache, ["ssp585"], (2050, 2080))
    a = heat.assets
    change = _pick(a, "F", "ssp585", "2050", "work_loss_change_pp")
    assert change.low == pytest.approx(6.0) and change.high == pytest.approx(6.0)  # +2 pp per decade
    level = _pick(a, "F", "ssp585", "2050", "work_loss_pct")
    assert level.high > level.low  # levels still differ by model
    cdd = _pick(a, "O", "ssp585", "2080", "cdd_change_pct")
    assert cdd.central == pytest.approx(60.0)


def test_money_only_where_cost_given(cache, heat_portfolio):
    a = run_heat(heat_portfolio, cache, ["ssp585"], (2050,)).assets
    assert _pick(a, "F", "ssp585", "2050", "labour_cost_increase").central == pytest.approx(200_000 * 0.06)
    assert _pick(a, "O", "ssp585", "2050", "cooling_cost_increase").central == pytest.approx(50_000 * 0.3)
    assert a[(a.asset_id == "O") & (a.metric == "labour_cost_increase")].empty
    assert a[(a.asset_id == "H") & a.metric.str.startswith("work_loss")].empty  # residential: no workforce


def test_portfolio_totals(cache, heat_portfolio):
    totals = run_heat(heat_portfolio, cache, ["ssp585"], (2050,)).totals.set_index(["scenario", "horizon", "metric"])
    assert totals.loc[("ssp585", "2050", "labour_cost_increase"), "central"] == pytest.approx(12_000)
    assert totals.loc[("ssp585", "2050", "cdd_change_pct"), "central"] == pytest.approx(30.0)
    # Work loss averages over the assets that have a workforce, weighted by value
    assert totals.loc[("ssp585", "2050", "work_loss_change_pp"), "assets"] == 2


def test_engine_includes_heat_unless_disabled(cache, portfolio):
    assert run(portfolio, cache, ["ssp585"], (2050,)).heat is not None
    assert run(portfolio, cache, ["ssp585"], (2050,), include_heat=False).heat is None
