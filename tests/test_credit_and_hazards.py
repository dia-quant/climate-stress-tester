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
                "commissioning_year": [1985.0, None, 2015.0],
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
    assert (book["loan_amount"] <= plants.set_index("asset_id")["value"] * a.ltv + 1e-6).all()
    assert (book["ebitda"] / book["debt_service"] >= a.sizing_dscr - 1e-9).all()
    given = loan_book(plants.assign(loan_amount=[1e8, np.nan, np.nan]), a)
    assert given.at["C1", "loan_amount"] == 1e8


def test_credit_metrics_and_portfolio(cache, plants):
    r = run(plants, cache, ["ssp585"], (2050,), include_heat=False)
    c = credit_metrics(r)
    base = c[c.scenario == "baseline"].set_index("asset_id")
    fut = c[(c.scenario == "ssp585") & (c.horizon == "2050")].set_index("asset_id")
    mid = c[(c.scenario == "ssp585") & (c.horizon == "2030")].set_index("asset_id")
    assert (fut["climate_cost"] >= 0).all() and (fut["haircut"] <= fut["value"]).all()
    assert (mid["dscr"] <= mid["dscr_pre"] + 1e-9).all()  # climate never improves coverage
    assert fut.at["C1", "climate_cost"] > base.at["C1", "climate_cost"]  # hotter, drier, windier
    # 20-year loans from today: partly repaid by 2030, fully repaid by 2050.
    assert (mid["ead"] < base["ead"]).all() and (mid["ead"] > 0).all()
    assert (fut["ead"] == 0).all() and (fut["el"] == 0).all() and fut["grade"].isna().all()
    table = migration(c, "ssp585", "2030")
    assert table.values.sum() == 3 and list(table.columns) == list(GRADES)
    assert migration(c, "ssp585", "2050").values.sum() == 0  # nothing left to migrate
    pc = portfolio_credit(c, exclude={"C2"}).set_index(["scenario", "horizon"])
    assert pc.at[("ssp585", "2030"), "loans"] == 2 and pc.at[("ssp585", "2050"), "loans"] == 0
    assert np.isnan(pc.at[("ssp585", "2050"), "el_bps"])


def test_transition_cost(cache, plants):
    r = run(plants, cache, ["ssp585"], (2050,), include_heat=False)
    assert carbon_price("net_zero_2050", "baseline") == 0
    assert carbon_price("net_zero_2050", "2050") > carbon_price("current_policies", "2050")
    c = credit_metrics(r, transition="net_zero_2050").set_index(["asset_id", "scenario", "horizon"])
    assert c.at[("C1", "baseline", "baseline"), "transition_cost"] == 0
    coal, gas = c.at[("C1", "ssp585", "2050"), "transition_cost"], c.at[("G1", "ssp585", "2050"), "transition_cost"]
    assert coal > gas > 0
    # With plants at today's output, full pass-through leaves no transition cost.
    fixed_output = CreditAssumptions(carbon_pass_through=1.0, merchant_pass_through=1.0, output_response="fixed")
    assert credit_metrics(r, fixed_output, transition="net_zero_2050")["transition_cost"].abs().max() == 0
    # With the volume response, lost output still costs money even when carbon is fully passed through.
    full = credit_metrics(
        r, CreditAssumptions(carbon_pass_through=1.0, merchant_pass_through=1.0), transition="net_zero_2050"
    )
    assert full["carbon_cost"].abs().max() == 0 and full["transition_cost"].max() > 0


def test_volume_response(cache, plants):
    import numpy as np

    from stresstest.transition import MODELS, utilisation

    assert utilisation("net_zero_2050", "baseline", "India", "Coal", "GCAM") == 1
    assert utilisation("none", "2050", "India", "Coal", "GCAM") == 1
    assert utilisation("net_zero_2050", "2050", "India", "Nuclear", "GCAM") == 1  # not projected: unchanged
    # Coal is phased out under Net Zero 2050; Current Policies keeps existing Indian coal running (capped at 1).
    assert utilisation("net_zero_2050", "2050", "India", "Coal", "GCAM") < 0.05
    assert utilisation("current_policies", "2050", "India", "Coal", "GCAM") == 1

    r = run(plants, cache, ["ssp585"], (2050,), include_heat=False)
    for t in ("current_policies", "ndcs", "net_zero_2050"):
        c = credit_metrics(r, transition=t)
        assert c["utilisation"].between(0, 1).all()
        assert (c["transition_cost"] <= c["ebitda"] + 1e-6).all()  # a plant cannot lose more than it earns
        assert (c["output_loss"] >= -1e-6).all() and (c["carbon_cost"] >= 0).all()
        assert np.allclose(c["transition_cost"], c["carbon_cost"] + c["output_loss"])
        # The median case uses one NGFS model per scenario and horizon, for every plant.
        assert (c[c.scenario != "baseline"].groupby(["scenario", "horizon"])["ngfs_model"].nunique() == 1).all()
        prices = {m: credit_metrics(r, transition=t, carbon_model=m)["carbon_price"].to_numpy() for m in MODELS}
        assert all(any(np.isclose(p, prices[m][i]) for m in MODELS) for i, p in enumerate(c["carbon_price"]))
    # Volume response off: the old carbon-only cost on today's output.
    off = credit_metrics(r, CreditAssumptions(output_response="fixed"), transition="net_zero_2050")
    assert (off["utilisation"] == 1).all()
    a = CreditAssumptions()
    effective = a.contracted_share * a.carbon_pass_through + (1 - a.contracted_share) * a.merchant_pass_through
    expected = off["emissions_t"] * off["carbon_price"] * (1 - effective)
    assert np.allclose(off["transition_cost"], expected)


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


def test_oldest_first():
    from stresstest.transition import fleet_position, oldest_first_share

    # Position: share of the fleet's capacity commissioned before and up to the plant's year.
    old, new = fleet_position("India", "Coal", 1975), fleet_position("India", "Coal", 2015)
    assert 0 <= old[0] <= old[1] < new[0] <= new[1] <= 1
    assert fleet_position("India", "Coal", float("nan")) is None
    assert fleet_position("Brazil", "Coal", 2000) == fleet_position("World", "Coal", 2000)  # world profile
    # A cohort before the cut closes, one after it keeps today's output, one straddling it shares the cut.
    assert oldest_first_share(0.5, (0.1, 0.2)) == 0
    assert oldest_first_share(0.5, (0.7, 0.8)) == 1
    assert abs(oldest_first_share(0.5, (0.4, 0.6)) - 0.5) < 1e-12
    # Unknown position, or a fleet unchanged or gone: the fleet average.
    assert oldest_first_share(0.37, None) == 0.37
    assert oldest_first_share(1.0, (0.0, 0.1)) == 1 and oldest_first_share(0.0, (0.9, 1.0)) == 0
    # Averaged over the whole fleet, output kept equals the fleet's utilisation.
    import numpy as np

    from stresstest.transition import age_profile

    t = age_profile()
    t = t[(t.region == "India") & (t.fuel == "Coal")].sort_values("commissioning_year")
    share = (t.capacity_mw / t.capacity_mw.sum()).to_numpy()
    edges = np.concatenate([[0], np.cumsum(share)])
    for u in (0.2, 0.5, 0.9):
        kept = sum(s_ * oldest_first_share(u, (lo, hi)) for s_, lo, hi in zip(share, edges[:-1], edges[1:]))
        assert abs(kept - u) < 1e-9


def test_output_responses_on_plants(cache, plants):
    import numpy as np

    r = run(plants, cache, ["ssp585"], (2050,), include_heat=False)
    out = {
        mode: credit_metrics(r, CreditAssumptions(output_response=mode), transition="ndcs", carbon_model="GCAM")
        for mode in ("oldest_first", "uniform", "fixed")
    }
    fut = {k: v[(v.scenario == "ssp585") & (v.horizon == "2050")].set_index("asset_id") for k, v in out.items()}
    assert (fut["fixed"]["utilisation"] == 1).all()
    for mode in ("oldest_first", "uniform"):
        f = fut[mode]
        assert ((f["utilisation"] == 0) == f["retired"]).all()
        assert (f["transition_cost"] <= f["ebitda"] + 1e-6).all()
    # Oldest first: the old coal plant closes before the newer gas plant; the plant with no year (C2)
    # follows its fleet's average, as under the uniform response.
    oldest, uniform = fut["oldest_first"], fut["uniform"]
    assert oldest.at["C1", "utilisation"] <= uniform.at["C1", "utilisation"]
    assert oldest.at["G1", "utilisation"] >= uniform.at["G1", "utilisation"]
    c2 = (oldest.at["C2", "utilisation"], uniform.at["C2", "utilisation"])
    assert np.isclose(*c2) or oldest.at["C2", "retired"]


def test_amortisation():
    from stresstest.credit import remaining_balance

    assert remaining_balance(100, 0.085, 20, 0) == 100 and remaining_balance(100, 0.085, 20, 20) == 0
    assert remaining_balance(100, 0.085, 20, -3) == 100  # not started yet
    b = [float(remaining_balance(100, 0.085, 20, t)) for t in range(21)]
    assert all(x > y for x, y in zip(b, b[1:]))  # falls every year
    # Level payments: payment = interest on the balance + the fall in the balance.
    pay = 100 / float(annuity_factor(0.085, 20))
    assert all(abs(pay - (0.085 * b[t] + b[t] - b[t + 1])) < 1e-9 for t in range(20))


def test_lifetime_credit(cache, plants):
    from stresstest.credit import TODAY_CLIMATE, lifetime_credit, portfolio_lifetime

    r = run(plants, cache, ["ssp585"], (2030, 2050), include_heat=False)
    for t in ("none", "ndcs"):
        c = credit_metrics(r, transition=t)
        loans, years = lifetime_credit(c, transition=t)
        assert set(loans["scenario"]) == {TODAY_CLIMATE, "ssp585"}
        assert loans["lifetime_pd"].between(0, 1).all() and (loans["lifetime_el"] >= 0).all()
        # Years run from today to maturity; balances fall to zero, and so does the loss.
        assert years["year"].min() == 2025 and years["year"].max() == 2044
        last = years[years["year"] == 2044]
        assert (last["ead"] < years[years["year"] == 2025]["ead"].to_numpy()).all()
        # Lifetime loss is at most every year's balance times the worst LGD.
        a = CreditAssumptions()
        bound = years.groupby(["asset_id", "scenario"])["ead"].max() * a.lgd_cap
        el = loans.set_index(["asset_id", "scenario"])["lifetime_el"]
        assert (el <= bound.reindex(el.index) + 1e-6).all()
    life = portfolio_lifetime(loans).set_index("scenario")
    # Transition and climate change only add risk compared with today's climate.
    assert life.at["ssp585", "lifetime_el"] >= life.at[TODAY_CLIMATE, "lifetime_el"] - 1e-6
    # Existing loans that started earlier have less left to lose.
    older = plants.assign(loan_start_year=[2015.0, 2015.0, 2015.0])
    c_old = credit_metrics(run(older, cache, ["ssp585"], (2030, 2050), include_heat=False))
    l_old, _ = lifetime_credit(c_old)
    assert (l_old.groupby("scenario")["ead_today"].sum() < loans.groupby("scenario")["ead_today"].sum()).all()


def test_more_pass_through_never_raises_lifetime_loss(cache, plants):
    from stresstest.credit import lifetime_credit, portfolio_lifetime

    r = run(plants, cache, ["ssp585"], (2030, 2050), include_heat=False)
    from stresstest.credit import MODELS

    for t in ("current_policies", "ndcs", "net_zero_2050"):
        for model in MODELS:  # with the NGFS run held fixed
            losses = []
            for pt in (0.0, 0.5, 0.75, 1.0):
                a = CreditAssumptions(carbon_pass_through=pt)
                loans, _ = lifetime_credit(credit_metrics(r, a, transition=t, carbon_model=model), a, t, model)
                losses.append(portfolio_lifetime(loans).set_index("scenario").at["ssp585", "lifetime_el"])
            assert all(x >= y - 1e-6 for x, y in zip(losses, losses[1:])), (t, model, losses)


def test_lifetime_migration(cache, plants):
    from stresstest.credit import lifetime_credit, lifetime_migration

    r = run(plants, cache, ["ssp585"], (2030, 2050), include_heat=False)
    c = credit_metrics(r, transition="ndcs")
    loans, _ = lifetime_credit(c, transition="ndcs")
    table = lifetime_migration(c, loans, "ssp585")
    assert table.values.sum() == 3 and list(table.columns) == list(GRADES)
    # The worst rating before repayment is never better than today's.
    order = {g: i for i, g in enumerate(GRADES)}
    assert all(order[w] >= order[t] for t in GRADES for w in GRADES if table.at[t, w] > 0)
    assert lifetime_migration(c, loans, "ssp585", exclude={"C1"}).values.sum() == 2


def test_pass_through_split_by_contract(cache, plants):
    r = run(plants, cache, ["ssp585"], (2030, 2050), include_heat=False)
    base = dict(output_response="fixed", carbon_pass_through=0.8, merchant_pass_through=0.2)
    cost = {}
    for share in (0.0, 0.5, 1.0):
        c = credit_metrics(r, CreditAssumptions(contracted_share=share, **base), transition="ndcs")
        cost[share] = c[(c.scenario == "ssp585") & (c.horizon == "2050")].set_index("asset_id")["carbon_cost"]
    # More output under contracts (passing through more) means less carbon cost kept by the plant.
    assert (cost[1.0] <= cost[0.5] + 1e-6).all() and (cost[0.5] <= cost[0.0] + 1e-6).all()
    # The blend is linear in the contracted share.
    assert ((cost[0.5] - (cost[0.0] + cost[1.0]) / 2).abs() < 1e-3).all()
    # A portfolio column overrides the default for that plant only.
    one = plants.assign(contracted_share=[1.0, None, None])
    c = credit_metrics(
        run(one, cache, ["ssp585"], (2030, 2050), include_heat=False),
        CreditAssumptions(contracted_share=0.0, **base),
        transition="ndcs",
    )
    got = c[(c.scenario == "ssp585") & (c.horizon == "2050")].set_index("asset_id")["carbon_cost"]
    assert abs(got["C1"] - cost[1.0]["C1"]) < 1e-3 and abs(got["C2"] - cost[0.0]["C2"]) < 1e-3


def test_constant_book(cache, plants):
    from stresstest.credit import CONSTANT_BOOK_END, TODAY_CLIMATE, lifetime_credit, portfolio_lifetime

    r = run(plants, cache, ["ssp585"], (2030, 2050, 2080), include_heat=False)
    runoff, const = CreditAssumptions(), CreditAssumptions(loan_book="constant")
    c_run, c_con = credit_metrics(r, runoff), credit_metrics(r, const)
    late = c_con[c_con.horizon == "2080"]
    assert (late["ead"] == late["loan_amount"]).all() and late["outstanding"].all()
    assert (c_run[c_run.horizon == "2080"]["ead"] == 0).all()
    l_run, _ = lifetime_credit(c_run, runoff)
    l_con, y_con = lifetime_credit(c_con, const)
    assert y_con["year"].max() == CONSTANT_BOOK_END
    life_run = portfolio_lifetime(l_run).set_index("scenario")
    life_con = portfolio_lifetime(l_con).set_index("scenario")
    assert (life_con["lifetime_el"] >= life_run["lifetime_el"] - 1e-6).all()
    # Physical climate change after today's loans mature shows up only in the constant book.
    uplift_run = life_run.at["ssp585", "lifetime_el"] - life_run.at[TODAY_CLIMATE, "lifetime_el"]
    uplift_con = life_con.at["ssp585", "lifetime_el"] - life_con.at[TODAY_CLIMATE, "lifetime_el"]
    assert uplift_con >= uplift_run - 1e-6
    # Defaulted loans are not replaced, so no loan can lose more than its LGD cap times the principal.
    principal = c_con.drop_duplicates("asset_id").set_index("asset_id")["loan_amount"]
    bound = const.lgd_cap * l_con["asset_id"].map(principal)
    assert (l_con["lifetime_el"] <= bound + 1e-6).all()
