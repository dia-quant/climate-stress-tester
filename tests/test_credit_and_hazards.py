import numpy as np
import pandas as pd
import pytest

from stresstest import run, validate
from stresstest.credit import (
    GRADES,
    CreditAssumptions,
    annuity_factor,
    credit_metrics,
    grade_for,
    loan_book,
    migration,
    portfolio_credit,
)
from stresstest.downtime import downtime_days
from stresstest.hazards.wind import V_THRESHOLD, damage_fraction, speeds_for_horizon, v_half_for
from stresstest.plant_risk import cooling_types, drought_loss_share, heat_loss_share
from stresstest.screening import level
from stresstest.transition import carbon_price


@pytest.fixture
def plants():
    """Two coal plants and a gas plant: one inland in the cyclone belt, one inland outside it, one coastal."""
    return validate(
        pd.DataFrame(
            {
                "asset_id": ["C1", "C2", "G1"],
                "name": ["Inland coal", "Northern coal", "Coastal gas"],
                "lat": [24.1, 48.85, 19.0],
                "lon": [82.7, 2.35, 72.84],
                "value": [1.2e9, 1.2e9, 0.7e9],
                "asset_type": ["industrial"] * 3,
                "capacity_mw": [1000.0, 1000.0, 1000.0],
                "fuel": ["Coal", "Coal", "Gas"],
            }
        )
    )


# --- downtime and chronic hazards -------------------------------------------------------------------------------


def test_flood_downtime_curve():
    np.testing.assert_allclose(downtime_days([0.0, 0.1, 0.5, 1.0, 3.0]), [0, 1, 30, 365, 365])
    assert downtime_days(-1.0) == 0


def test_heat_loss_hits_gas_harder_than_steam():
    hist = np.array([200, 80, 20, 1, 0, 0, 0], dtype=float)
    hot = np.array([300, 200, 100, 40, 10, 0, 0], dtype=float)
    gas, steam = heat_loss_share(hist, hot, "gas"), heat_loss_share(hist, hot, "steam")
    assert gas > steam > 0
    assert heat_loss_share(hist, np.zeros(7), "steam") == 0  # never above the design temperature


def test_drought_spares_gas_and_seawater_cooling():
    dry = np.array([10, 6, 4, 3, 2, 1, 0.5])
    assert drought_loss_share(dry, "steam", "freshwater") > 0
    assert drought_loss_share(dry, "gas", "freshwater") == 0
    assert drought_loss_share(dry, "steam", "seawater") == 0


def test_cooling_inferred_from_coast_unless_given(plants):
    inferred = cooling_types(plants)
    assert inferred["G1"] == "seawater" and inferred["C1"] == "freshwater"
    given = cooling_types(plants.assign(cooling=["seawater", None, "freshwater"]))
    assert given["C1"] == "seawater" and given["G1"] == "freshwater"


def test_engine_adds_chronic_downtime_for_plants_only(cache, plants, portfolio):
    chronic = run(plants, cache, ["ssp585"], (2050,), include_heat=False).chronic
    assert set(chronic["asset_id"]) == {"C1", "C2", "G1"}
    future = chronic[(chronic.scenario == "ssp585") & (chronic.horizon == "2050")].set_index(["asset_id", "hazard"])
    assert future.at[("C1", "drought"), "central"] > 0
    assert future.at[("G1", "drought"), "central"] == 0  # gas and coastal
    assert run(portfolio, cache, ["ssp585"], (2050,), include_heat=False).chronic.empty  # no plants


# --- cyclone wind -----------------------------------------------------------------------------------------------


def test_wind_damage_function():
    v_half, basin = v_half_for("China")
    assert basin == "WP3"
    assert damage_fraction(V_THRESHOLD - 1, v_half) == 0
    assert damage_fraction(v_half, v_half) == pytest.approx(0.5)
    assert v_half_for("France")[1] == "global"
    np.testing.assert_allclose(speeds_for_horizon(np.array([40.0]), np.array([50.0]), 2030), [45.0])
    np.testing.assert_allclose(speeds_for_horizon(np.array([40.0]), np.array([50.0]), 2080), [50.0])


def test_engine_includes_wind_in_total(cache, plants):
    r = run(plants, cache, ["ssp585"], (2050,), include_heat=False)
    eal = r.assets[(r.assets.metric == "eal") & (r.assets.scenario == "ssp585") & (r.assets.horizon == "2050")]
    wind = eal[eal.hazard == "cyclone_wind"].set_index("asset_id")["central"]
    assert wind["C1"] > 0 and wind["C2"] == 0  # 24°N is in the synthetic cyclone belt; 49°N is not
    total = eal[eal.hazard == "total"].set_index("asset_id")["central"]
    parts = eal[eal.hazard != "total"].groupby("asset_id")["central"].sum()
    np.testing.assert_allclose(total.sort_index(), parts.sort_index())


# --- credit -----------------------------------------------------------------------------------------------------


def test_annuity_and_grades():
    assert annuity_factor(0.0, 10) == pytest.approx(10)
    assert annuity_factor(0.1, 1) == pytest.approx(1 / 1.1)
    grades, pds = grade_for(np.array([2.5, 1.5, 0.5]))
    assert list(grades) == ["A", "BB", "CC"]
    assert pds[0] < pds[1] < pds[2]


def test_debt_is_sized_to_lower_of_ltv_and_dscr(plants):
    a = CreditAssumptions()
    book = loan_book(plants, a)
    assert (book["ead"] <= plants.set_index("asset_id")["value"] * a.ltv + 1e-6).all()
    assert (book["ebitda"] / book["debt_service"] >= a.sizing_dscr - 1e-9).all()
    given = loan_book(plants.assign(loan_amount=[1e8, np.nan, np.nan]), a)
    assert given.at["C1", "ead"] == 1e8


def test_credit_metrics_and_portfolio(cache, plants):
    r = run(plants, cache, ["ssp585"], (2050,), include_heat=False)
    c = credit_metrics(r)
    base = c[c.scenario == "baseline"].set_index("asset_id")
    fut = c[(c.scenario == "ssp585") & (c.horizon == "2050")].set_index("asset_id")
    assert (fut["climate_cost"] >= 0).all() and (fut["haircut"] <= fut["value"]).all()
    assert (fut["dscr"] <= fut["dscr_pre"] + 1e-9).all()  # climate never improves coverage
    assert fut.at["C1", "climate_cost"] > base.at["C1", "climate_cost"]  # hotter, drier, windier
    table = migration(c, "ssp585", "2050")
    assert table.values.sum() == 3 and list(table.columns) == list(GRADES)
    pc = portfolio_credit(c, exclude={"C2"})
    assert (pc["loans"] == 2).all()


def test_transition_cost(cache, plants):
    r = run(plants, cache, ["ssp585"], (2050,), include_heat=False)
    assert carbon_price("net_zero_2050", "baseline") == 0
    assert carbon_price("net_zero_2050", "2050") > carbon_price("current_policies", "2050")
    c = credit_metrics(r, transition="net_zero_2050").set_index(["asset_id", "scenario", "horizon"])
    assert c.at[("C1", "baseline", "baseline"), "transition_cost"] == 0
    coal, gas = c.at[("C1", "ssp585", "2050"), "transition_cost"], c.at[("G1", "ssp585", "2050"), "transition_cost"]
    assert coal > gas > 0
    full = credit_metrics(r, CreditAssumptions(carbon_pass_through=1.0), transition="net_zero_2050")
    assert full["transition_cost"].abs().max() == 0


# --- screening --------------------------------------------------------------------------------------------------


def test_screening_levels(cache, plants):
    edges = (0.05, 0.15, 0.30, 0.50)
    assert [level(v, edges) for v in (0.0, 0.1, 0.2, 0.4, 0.9, float("nan"))] == [0, 1, 2, 3, 4, 0]
    s = run(plants, cache, ["ssp585"], (2050,), include_heat=False).screening
    assert set(s["screen"]) == {"wildfire", "hail"} and set(s["period"]) == {"today", "2050"}


def test_riverine_delta_starts_every_model_at_the_observed_baseline():
    import pandas as pd

    from stresstest.engine import MEMBER_KEYS, delta_correct_riverine

    rows = [
        ("A", "riverine_flood", "baseline", "baseline", "WATCH", [0.0, 0.5, 1.0]),
        ("A", "riverine_flood", "ssp585", "2030", "M1", [0.0, 0.2, 0.4]),  # model drier than observed
        ("A", "riverine_flood", "ssp585", "2050", "M1", [0.1, 0.3, 0.2]),
        ("A", "coastal_flood", "ssp585", "2050", "p50", [0.0, 9.0, 9.0]),  # untouched
    ]
    depths = pd.DataFrame([[*r[:5], *r[5]] for r in rows], columns=[*MEMBER_KEYS, 10, 100, 1000])
    out = delta_correct_riverine(depths, "2030").set_index(MEMBER_KEYS)
    assert list(out.loc[("A", "riverine_flood", "ssp585", "2030", "M1")].round(6)) == [0.0, 0.5, 1.0]
    # +0.1 / +0.1 / -0.2 change on top of the baseline, kept rising with return period.
    assert list(out.loc[("A", "riverine_flood", "ssp585", "2050", "M1")].round(6)) == [0.1, 0.6, 0.8]
    assert list(out.loc[("A", "coastal_flood", "ssp585", "2050", "p50")]) == [0.0, 9.0, 9.0]


def test_ngfs_carbon_prices():
    from stresstest.transition import TRANSITION_NAMES, USD2010_TO_USD2024, price_region, price_table

    t = price_table()
    assert set(TRANSITION_NAMES) - {"none"} == set(t["scenario"])
    assert {"India", "World"} <= set(t["region"]) and t.groupby(["region", "scenario"])["model"].nunique().eq(3).all()
    # Every scenario and region is priced at every horizon, and today carries no price.
    for s in set(t["scenario"]):
        for region in ("India", "World"):
            assert carbon_price(s, "baseline", region) == 0
            assert all(carbon_price(s, h, region) >= 0 for h in ("2030", "2050", "2080"))
    # Median of the three models; a single model can be picked.
    models = [carbon_price("net_zero_2050", "2050", "India", m) for m in ("GCAM", "MESSAGEix-GLOBIOM", "REMIND-MAgPIE")]
    assert carbon_price("net_zero_2050", "2050", "India") == sorted(models)[1]
    # Converts 2010 to 2024 dollars.
    row = t[(t.region == "World") & (t.model == "GCAM") & (t.scenario == "ndcs")].set_index("year")
    expected = row.at[2050, "price_usd2010_per_t"] * USD2010_TO_USD2024
    assert abs(carbon_price("ndcs", "2050", "World", "GCAM") - expected) < 1e-6
    # Countries without their own path use the world price.
    assert price_region("India") == "India" and price_region("Brazil") == "World" and price_region(None) == "World"
