"""Credit translation: physical climate losses -> collateral, coverage, PD and expected loss.

For each asset, treated as the collateral and cash-flow source of one loan:

1. **Annual climate cost.** Expected annual flood damage (net of any insurance)
   plus business interruption: expected downtime days x earnings lost per day
   offline. The same for the 1-in-100 year event year.
2. **Collateral haircut.** The annual climate cost capitalised over the asset's
   remaining life (an income-approach valuation): ``cost x annuity factor``.
3. **LTV.** Loan / value, before and after the haircut.
4. **DSCR.** (EBITDA - annual climate cost) / debt service, for an average year
   and for the 1-in-100 year event year (the stress that triggers defaults).
5. **Climate-adjusted rating and PD.** Average-year DSCR mapped to a rating on the master scale
   (``DSCR_SCALE``): DSCR thresholds are a judgement, PDs are Moody's long-run one-year default rates;
   replace both with your institution's own.
6. **Expected loss.** PD x LGD x exposure, with LGD rising as the collateral
   value falls: ``LGD = 1 - recovery x adjusted value / exposure`` (bounded).

**Transition cost** (with an NGFS scenario) joins the physical cost in every step. For a fossil
plant it is the fall in EBITDA from three effects, each from the same NGFS model run:

* utilisation ``u`` (``transition.utilisation``): the plant sells ``u`` times today's output,
  losing contribution margin while fixed costs stay;
* carbon cost on the tonnes still emitted: ``emissions x u x price x (1 - pass-through)``;
* retirement: a plant whose EBITDA would turn negative is mothballed (EBITDA floored at zero)
  rather than run at a loss.

``transition EBITDA = max(contribution x u - carbon - fixed costs, 0)`` and
``transition cost = EBITDA today - transition EBITDA``, where contribution is revenue x the
contribution margin and fixed costs = contribution - EBITDA today. The central case is the NGFS model
whose run gives the median lifetime loss for the portfolio (``central_model``).

``output_response`` says how a fuel's falling generation is shared among plants: ``oldest_first``
(default) closes plants in order of commissioning year, by each plant's place in its national fleet's
age profile (``transition.oldest_first_share``), while the rest run at today's output; ``uniform`` has
every plant run less by the same share; ``fixed`` keeps today's output, so the transition cost is the
carbon cost alone. Other assets pay carbon on ``annual_emissions_t``.

Where the portfolio gives no ``loan_amount``, debt is sized as a project-finance
lender would: the lower of an LTV cap and the amount a minimum DSCR supports.

Loan terms and plant economics are rarely public. Every input has a default in
``CreditAssumptions`` and can be overridden per asset with a portfolio column of
the same name (``loan_amount``, ``loan_tenor_years``, ``interest_rate``,
``annual_ebitda``, ``tariff_per_mwh``, ``capacity_factor``, ``insured_share``).
Results are only as good as these inputs: treat them as a screening view.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .engine import TOTAL, StressTestResult
from .transition import (
    BASE_YEAR,
    MEDIAN,
    MODELS,
    NONE,
    annual_emissions,
    carbon_price,
    fleet_position,
    oldest_first_share,
    price_region,
    utilisation,
)

HOURS_PER_YEAR = 8760.0

# Master scale: minimum average-year DSCR for each rating (a stated judgement) and a one-year PD. The PDs are
# Moody's average one-year default rates for the matching letter rating, 1983-2006 (Moody's, "Corporate Default
# and Recovery Rates, 1920-2006", Exhibit 25; data/reference/moodys_default_rates_1983_2006.csv):
# A = A, BBB = Baa, BB = Ba, B = B, CCC = Caa, CC = Ca-C. As a check, Moody's project finance study puts the
# first-year default rate of project finance bank loans at 1.08% (1983-2018), close to the BB (Ba) PD that a
# loan sized at 1.5x DSCR starts at. Replace both with your institution's own scale.
DSCR_SCALE: tuple[tuple[str, float, float], ...] = (
    ("A", 2.00, 0.00020),
    ("BBB", 1.60, 0.00208),
    ("BB", 1.35, 0.01269),
    ("B", 1.15, 0.05262),
    ("CCC", 1.00, 0.17141),
    ("CC", -np.inf, 0.33643),
)
MASTER_SCALE_SOURCE = {"A": "A", "BBB": "Baa", "BB": "Ba", "B": "B", "CCC": "Caa", "CC": "Ca-C"}
GRADES = tuple(g for g, _, _ in DSCR_SCALE)


@dataclass
class CreditAssumptions:
    """Defaults used where the portfolio has no column of the same name."""

    # Debt sizing where the portfolio gives no loan_amount: the lower of an LTV cap and the amount a
    # minimum DSCR can support, as in project finance. Every loan therefore starts bankable.
    ltv: float = 0.60
    sizing_dscr: float = 1.50
    loan_tenor_years: float = 20
    # Year loans start amortising (portfolio column loan_start_year overrides); today by default.
    loan_start_year: float = BASE_YEAR
    # "run_off": today's loans amortise and are gone at maturity. "constant": the book is held at today's
    # principal to CONSTANT_BOOK_END: refinanced at maturity instead of repaid, but not replaced after default.
    loan_book: str = "run_off"
    interest_rate: float = 0.085
    asset_life_years: float = 25  # horizon over which climate costs are capitalised
    discount_rate: float = 0.09
    insured_share: float = 0.0  # share of physical damage (flood, wind) covered by insurance
    # Share of carbon cost recovered through tariffs (e.g. "change in law" clauses in regulated PPAs).
    # Results are highly sensitive to it.
    carbon_pass_through: float = 0.80  # under long-term contracts (change-in-law clauses; partial, often late)
    merchant_pass_through: float = 0.30  # on open-market sales (partly through higher exchange prices)
    # Share of output sold under long-term contracts (portfolio column contracted_share overrides). In India
    # short-term transactions were 13.03% of total generation in 2024-25 (CERC, Report on Short-term Power
    # Market in India 2024-25, Table 9), so about 87% is contracted.
    contracted_share: float = 0.87
    # How fossil plants follow their fuel's falling generation in the NGFS scenario (see OUTPUT_RESPONSES).
    output_response: str = "oldest_first"
    # Share of the climate-adjusted collateral value realised in a distressed sale. Calibrated so the book's
    # exposure-weighted LGD today is about 20.5%, matching the 79.5% average ultimate recovery of project
    # finance bank loans in Moody's "Default and recovery rates for project finance bank loans, 1983-2018"
    # (Aug 2020; Moody's basis).
    recovery_rate: float = 0.465
    lgd_floor: float = 0.15
    lgd_cap: float = 0.90
    # Power plants (assets with capacity_mw), by fuel; "default" for anything else
    tariff_per_mwh: float = 60.0  # in the portfolio currency
    capacity_factor: dict[str, float] = field(
        default_factory=lambda: {"Coal": 0.60, "Gas": 0.45, "Oil": 0.30, "Nuclear": 0.80, "default": 0.50}
    )
    ebitda_margin: dict[str, float] = field(
        default_factory=lambda: {"Coal": 0.35, "Gas": 0.30, "Oil": 0.25, "Nuclear": 0.60, "default": 0.30}
    )
    # Earnings lost per day offline, as a share of that day's revenue (revenue less fuel saved)
    contribution_margin: dict[str, float] = field(
        default_factory=lambda: {"Coal": 0.45, "Gas": 0.40, "Oil": 0.35, "Nuclear": 0.70, "default": 0.40}
    )
    # Other assets: EBITDA as a share of value
    ebitda_yield: float = 0.12


def remaining_balance(
    loan: np.ndarray | float, rate: np.ndarray | float, tenor: np.ndarray | float, years_elapsed: np.ndarray | float
) -> np.ndarray:
    """Outstanding balance of a level-payment (annuity) loan after ``years_elapsed`` years.

    The full amount before the loan starts, zero from maturity on.
    """
    loan, rate, tenor, t = (np.asarray(x, dtype=float) for x in (loan, rate, tenor, years_elapsed))
    payment = loan / annuity_factor(rate, tenor)
    left = np.clip(tenor - np.clip(t, 0, None), 0, None)
    return np.where(left > 0, payment * annuity_factor(rate, left), 0.0)


def annuity_factor(rate: float | np.ndarray, years: float | np.ndarray) -> np.ndarray:
    """Present value of 1 a year for ``years`` years at ``rate``."""
    rate = np.asarray(rate, dtype=float)
    years = np.asarray(years, dtype=float)
    return np.where(rate > 0, (1 - (1 + rate) ** -years) / np.where(rate > 0, rate, 1), years)


def grade_for(dscr: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Grade and PD for each DSCR on the master scale."""
    dscr = np.asarray(dscr, dtype=float)
    grades = np.full(dscr.shape, GRADES[-1], dtype=object)
    pds = np.full(dscr.shape, DSCR_SCALE[-1][2])
    for grade, floor, pd_ in reversed(DSCR_SCALE[:-1]):
        sel = dscr >= floor
        grades[sel] = grade
        pds[sel] = pd_
    return grades, pds


def _column(pf: pd.DataFrame, name: str, default: pd.Series | float) -> pd.Series:
    if name in pf.columns:
        given = pd.to_numeric(pf[name], errors="coerce")
        return given.fillna(default) if isinstance(default, pd.Series) else given.fillna(default)
    return default if isinstance(default, pd.Series) else pd.Series(default, index=pf.index, dtype=float)


OUTPUT_RESPONSES = {
    "oldest_first": "Oldest Plants Retire First",
    "uniform": "All Plants Run Less Equally",
    "fixed": "Output Unchanged (Carbon Only)",
}


LOAN_BOOKS = {
    "run_off": "Run-Off: Today's Loans Amortise",
    "constant": "Constant: Refinanced at Maturity",
}
CONSTANT_BOOK_END = 2080  # last year of the constant-book view (the last climate horizon)


def _commissioning_years(pf: pd.DataFrame, is_plant: pd.Series) -> pd.Series:
    """Commissioning year per plant (NaN where unknown: such plants follow the fleet average)."""
    years = pd.to_numeric(pf.get("commissioning_year", pd.Series(np.nan, index=pf.index)), errors="coerce")
    return years.where(is_plant)


def loan_book(portfolio: pd.DataFrame, a: CreditAssumptions) -> pd.DataFrame:
    """Per-asset loan and earnings inputs (portfolio columns override the defaults)."""
    pf = portfolio.set_index("asset_id")
    fuel = pf["fuel"].fillna("default") if "fuel" in pf.columns else pd.Series("default", index=pf.index)

    def by_fuel(table: dict[str, float]) -> pd.Series:
        return fuel.map(lambda f: table.get(f, table["default"])).astype(float)

    is_plant = pf["capacity_mw"].notna() if "capacity_mw" in pf.columns else pd.Series(False, index=pf.index)
    capacity = pd.to_numeric(pf.get("capacity_mw", pd.Series(np.nan, index=pf.index)), errors="coerce").fillna(0)
    tariff = _column(pf, "tariff_per_mwh", a.tariff_per_mwh)
    cf = _column(pf, "capacity_factor", by_fuel(a.capacity_factor))
    revenue = capacity * cf * HOURS_PER_YEAR * tariff  # zero for non-plants

    ebitda_default = np.where(is_plant, revenue * by_fuel(a.ebitda_margin), pf["value"] * a.ebitda_yield)
    book = pd.DataFrame(index=pf.index)
    book["value"] = pf["value"].astype(float)
    book["tenor"] = _column(pf, "loan_tenor_years", a.loan_tenor_years)
    book["rate"] = _column(pf, "interest_rate", a.interest_rate)
    book["ebitda"] = _column(pf, "annual_ebitda", pd.Series(ebitda_default, index=pf.index))
    supportable = book["ebitda"].clip(lower=0) * annuity_factor(book["rate"], book["tenor"]) / a.sizing_dscr
    book["loan_amount"] = _column(pf, "loan_amount", np.minimum(pf["value"] * a.ltv, supportable))
    book["debt_service"] = book["loan_amount"] / annuity_factor(book["rate"], book["tenor"])
    book["start_year"] = _column(pf, "loan_start_year", a.loan_start_year)
    book["maturity"] = book["start_year"] + book["tenor"]
    book["contribution"] = np.where(is_plant, revenue * by_fuel(a.contribution_margin), 0.0)
    book["lost_per_day"] = book["contribution"] / 365.0
    book["fuel"] = fuel.where(is_plant, None)
    book["capacity_mw"] = capacity
    book["commissioning_year"] = _commissioning_years(pf, is_plant)
    book["insured_share"] = _column(pf, "insured_share", a.insured_share).clip(0, 1)
    book["is_plant"] = is_plant
    book["emissions_t"] = annual_emissions(portfolio, cf)
    share = _column(pf, "contracted_share", a.contracted_share).clip(0, 1)
    book["contracted_share"] = share
    # Effective pass-through: contracted output at the contract rate, the rest at the open-market rate.
    book["pass_through"] = share * a.carbon_pass_through + (1 - share) * a.merchant_pass_through
    return book


def _plant_utilisation(m: pd.DataFrame, a: CreditAssumptions, transition: str, model: str) -> np.ndarray:
    """Output of each row relative to today under ``a.output_response``."""
    if a.output_response == "fixed":
        return np.ones(len(m))
    keys = zip(m["horizon"], m["carbon_region"], m["fuel"])
    fleet = np.array([utilisation(transition, h, r, f, model) for h, r, f in keys])
    if a.output_response == "uniform":
        return fleet
    if a.output_response != "oldest_first":
        raise ValueError(f"Unknown output_response {a.output_response!r}; use one of {list(OUTPUT_RESPONSES)}")
    # Oldest first: each plant's place in its national (or world) fleet by commissioning year.
    positions = [
        fleet_position(r, f, y) if pd.notna(f) else None
        for r, f, y in zip(m["carbon_region"], m["fuel"], m["commissioning_year"])
    ]
    return np.array([oldest_first_share(u, pos) for u, pos in zip(fleet, positions)])


def _transition_one(m: pd.DataFrame, a: CreditAssumptions, transition: str, model: str) -> dict[str, np.ndarray]:
    """Carbon price, utilisation, carbon cost and transition cost per row, for one NGFS model."""
    price = np.array([carbon_price(transition, h, r, model) for h, r in zip(m["horizon"], m["carbon_region"])])
    util = _plant_utilisation(m, a, transition, model)
    carbon = m["emissions_t"].to_numpy() * util * price * (1 - m["pass_through"].to_numpy())
    if a.output_response != "fixed":
        contribution = m["contribution"].to_numpy()
        ebitda = m["ebitda"].to_numpy()
        fixed = np.clip(contribution - ebitda, 0, None)
        running = contribution * util - carbon - fixed
        # A plant closed by the fleet's decline, or one that cannot cover its fixed costs on the days it is not
        # offline from floods, heat or drought, is retired: it runs at zero, emits nothing and loses today's whole
        # EBITDA. Counting downtime here means a running plant never loses more than it earns.
        days_up = 1 - np.clip(m["downtime_days"].to_numpy(dtype=float), 0, 365) / 365.0
        is_plant = m["is_plant"].to_numpy(dtype=bool)
        retired = is_plant & ((contribution * util * days_up - carbon - fixed < 0) | (util <= 0))
        util = np.where(retired, 0.0, util)
        carbon = np.where(retired, 0.0, carbon)
        plant_cost = np.where(retired, ebitda, ebitda - np.maximum(running, 0.0))
        cost = np.where(is_plant, plant_cost, carbon)
    else:
        retired = np.zeros(len(m), dtype=bool)
        cost = carbon
    return {
        "carbon_price": price,
        "utilisation": util,
        "carbon_cost": carbon,
        "transition_cost": cost,
        "retired": retired,
    }


def _add_transition(m: pd.DataFrame, a: CreditAssumptions, transition: str, model: str) -> None:
    """Transition columns for one NGFS model."""
    parts = _transition_one(m, a, transition, model)
    for key, values in parts.items():
        m[key] = values
    m["ngfs_model"] = np.where(m["scenario"] == "baseline", None, model) if transition != NONE else None
    m["output_loss"] = m["transition_cost"] - m["carbon_cost"]


def central_model(result: StressTestResult, a: CreditAssumptions, transition: str, band: str = "central") -> str:
    """The NGFS model whose run gives the median lifetime expected loss for this portfolio.

    One model is used for every year, so each loan follows a single, internally consistent NGFS run. Models
    are ranked at the assumptions given (``a``). To compare assumptions, such as pass-through levels, hold
    the model fixed: pass the model chosen here as ``carbon_model``.
    """
    if transition == NONE:
        return MODELS[0]
    losses = {}
    for model in MODELS:
        c = credit_metrics(result, a, band, transition, model)
        loans, _ = lifetime_credit(c, a, transition, model)
        losses[model] = float(loans["lifetime_el"].sum())
    ordered = sorted(MODELS, key=lambda mdl: (losses[mdl], MODELS.index(mdl)))
    return ordered[len(ordered) // 2]


def credit_metrics(
    result: StressTestResult,
    a: CreditAssumptions | None = None,
    band: str = "central",
    transition: str = NONE,
    carbon_model: str = MEDIAN,
) -> pd.DataFrame:
    """Credit metrics per asset, scenario and horizon (including today's baseline).

    ``band`` picks which climate estimate to use: "central", "low" or "high".
    ``transition`` adds the transition cost of an NGFS scenario (carbon and lost output, see the
    module docstring), for each asset's country with ``carbon_model`` (by default the model with the
    median lifetime loss, see ``central_model``).
    Also returns no-climate reference columns (``ltv_pre``, ``dscr_pre``, ``grade_pre``) and
    the physical / transition split of the annual cost.
    """
    a = a or CreditAssumptions()
    if carbon_model == MEDIAN:
        carbon_model = central_model(result, a, transition, band)
    book = loan_book(result.portfolio, a)
    m = result.assets[result.assets["hazard"] == TOTAL].pivot_table(
        index=["asset_id", "scenario", "horizon"], columns="metric", values=band
    )
    m = m.reset_index().join(book, on="asset_id")
    for col in ("downtime_days", "downtime_rp100"):
        if col not in m:
            m[col] = 0.0
    # Chronic downtime (heat output loss, drought) adds to flood downtime in every year, event year included.
    m["flood_downtime_days"] = m["downtime_days"]
    m["chronic_days"] = 0.0
    if result.chronic is not None and not result.chronic.empty:
        chronic = result.chronic.groupby(["asset_id", "scenario", "horizon"])[band].sum()
        keys = list(zip(m["asset_id"], m["scenario"], m["horizon"]))
        m["chronic_days"] = [float(chronic.get(k, 0.0)) for k in keys]
    m["downtime_days"] = (m["flood_downtime_days"] + m["chronic_days"]).clip(upper=365)
    m["downtime_rp100"] = (m["downtime_rp100"] + m["chronic_days"]).clip(upper=365)

    pf = result.portfolio.set_index("asset_id")
    country = pf["country"] if "country" in pf.columns else pd.Series(None, index=pf.index, dtype=object)
    regions = {asset: price_region(c) for asset, c in country.items()}
    m["carbon_region"] = m["asset_id"].map(regions)
    _add_transition(m, a, transition, carbon_model)
    # A plant running less also loses less per day offline.
    m["lost_per_day"] = m["lost_per_day"] * m["utilisation"]

    damage_net = 1 - m["insured_share"]
    m["bi_loss"] = m["downtime_days"] * m["lost_per_day"]
    m["climate_cost"] = m["eal"] * damage_net + m["bi_loss"]
    # The 1-in-100 year event year: that event's damage and downtime. Where defences stop the event (or
    # most loss sits in rarer events), it can be below the average year; a stress year never costs less.
    m["event_cost"] = np.maximum(
        m["loss_rp100"] * damage_net + m["downtime_rp100"] * m["lost_per_day"], m["climate_cost"]
    )

    m["total_cost"] = m["climate_cost"] + m["transition_cost"]

    af = float(annuity_factor(a.discount_rate, a.asset_life_years))
    m["physical_haircut"] = np.minimum(m["climate_cost"] * af, m["value"])
    m["haircut"] = np.minimum(m["total_cost"] * af, m["value"])
    m["haircut_pct"] = m["haircut"] / m["value"] * 100
    m["adj_value"] = m["value"] - m["haircut"]
    # The loan amortises: at each horizon only the outstanding balance is at risk, and a repaid loan none.
    year = np.where(m["horizon"] == "baseline", BASE_YEAR, pd.to_numeric(m["horizon"], errors="coerce"))
    if a.loan_book == "constant":  # refinanced at maturity: today's exposure at every horizon
        m["ead"] = m["loan_amount"].astype(float)
    else:
        m["ead"] = remaining_balance(m["loan_amount"], m["rate"], m["tenor"], year - m["start_year"])
    live = m["ead"] > 0
    m["outstanding"] = live
    service = m["debt_service"].where(live)
    m["ltv_pre"] = m["loan_amount"] / m["value"]
    m["ltv"] = np.where(~live, 0.0, np.where(m["adj_value"] > 0, m["ead"] / m["adj_value"].clip(lower=1e-9), np.inf))
    m["dscr_pre"] = m["ebitda"] / service
    m["dscr"] = (m["ebitda"] - m["total_cost"]) / service
    m["dscr_event"] = (m["ebitda"] - m["event_cost"] - m["transition_cost"]) / service
    m["grade_pre"], m["pd_pre"] = grade_for(m["dscr_pre"].fillna(np.inf))
    m["grade"], m["pd"] = grade_for(m["dscr"].fillna(np.inf))
    for col, none in (("grade_pre", None), ("grade", None), ("pd_pre", 0.0), ("pd", 0.0)):
        m[col] = m[col].where(live, none)
    lgd = (1 - a.recovery_rate * m["adj_value"] / m["ead"].where(live)).clip(a.lgd_floor, a.lgd_cap)
    m["lgd"] = lgd.fillna(0.0)
    m["el"] = m["pd"] * m["lgd"] * m["ead"]
    keep = [
        "asset_id",
        "scenario",
        "horizon",
        "value",
        "loan_amount",
        "rate",
        "tenor",
        "start_year",
        "maturity",
        "outstanding",
        "ead",
        "ebitda",
        "debt_service",
        "bi_loss",
        "climate_cost",
        "event_cost",
        "haircut",
        "haircut_pct",
        "adj_value",
        "ltv_pre",
        "ltv",
        "dscr_pre",
        "dscr",
        "dscr_event",
        "grade_pre",
        "pd_pre",
        "grade",
        "pd",
        "lgd",
        "el",
        "downtime_days",
        "downtime_rp100",
        "flood_downtime_days",
        "chronic_days",
        "emissions_t",
        "is_plant",
        "fuel",
        "capacity_mw",
        "commissioning_year",
        "contribution",
        "contracted_share",
        "pass_through",
        "carbon_region",
        "carbon_price",
        "ngfs_model",
        "utilisation",
        "retired",
        "carbon_cost",
        "output_loss",
        "transition_cost",
        "total_cost",
        "physical_haircut",
    ]
    return m[keep]


def _weighted(values: pd.Series, weights: pd.Series) -> float:
    total = float(weights.sum())
    return float((values * weights).sum() / total) if total > 0 else 1.0


def portfolio_credit(credit: pd.DataFrame, exclude: set[str] | None = None) -> pd.DataFrame:
    """Portfolio view per scenario and horizon, optionally leaving out some assets (e.g. those flagged)."""
    if exclude:
        credit = credit[~credit["asset_id"].isin(exclude)]
    rows = []
    for (scenario, horizon), g in credit.groupby(["scenario", "horizon"], sort=False):
        live = g[g["outstanding"]]  # loans not yet repaid at this horizon
        ead = live["ead"].sum()
        rows.append(
            {
                "scenario": scenario,
                "horizon": horizon,
                "ead": ead,
                "outstanding_share": ead / g["loan_amount"].sum() if g["loan_amount"].sum() else 0.0,
                "el": live["el"].sum(),
                "el_bps": live["el"].sum() / ead * 1e4 if ead else np.nan,
                "haircut_pct": g["haircut"].sum() / g["value"].sum() * 100,
                "bi_loss": g["bi_loss"].sum(),
                "physical_cost": g["climate_cost"].sum(),
                "transition_cost": g["transition_cost"].sum(),
                "carbon_cost": g["carbon_cost"].sum(),
                "output_loss": g["output_loss"].sum(),
                "retired": int(g["retired"].sum()),
                # Emissions-weighted pass-through across the book (contracted and open-market sales).
                "pass_through": _weighted(g["pass_through"], g["emissions_t"]),
                # Output of fossil plants relative to today, weighted by their contribution margin.
                "fossil_utilisation": _weighted(g["utilisation"], g["contribution"].where(g["fuel"].notna(), 0)),
                "event_breaches": int((live["dscr_event"] < 1.0).sum()),
                "dscr_below_1": int((live["dscr"] < 1.0).sum()),
                "ltv_above_80": int((live["ltv"] > 0.80).sum()),
                "loans": len(live),
                "loans_total": len(g),
            }
        )
    return pd.DataFrame(rows)


def migration(credit: pd.DataFrame, scenario: str, horizon: str, exclude: set[str] | None = None) -> pd.DataFrame:
    """Counts of loans by grade today (rows) and in the scenario (columns)."""
    if exclude:
        credit = credit[~credit["asset_id"].isin(exclude)]
    today = credit[credit["scenario"] == "baseline"].set_index("asset_id")["grade"]
    future = credit[(credit["scenario"] == scenario) & (credit["horizon"] == horizon)].set_index("asset_id")["grade"]
    both = pd.DataFrame({"today": today, "future": future}).dropna()
    table = pd.crosstab(both["today"], both["future"]).reindex(index=GRADES, columns=GRADES, fill_value=0)
    return table


def lifetime_migration(
    credit: pd.DataFrame, loans: pd.DataFrame, scenario: str, exclude: set[str] | None = None
) -> pd.DataFrame:
    """Counts of loans by rating today (rows) and worst rating before repayment (columns), from
    ``lifetime_credit``'s loan table."""
    today = credit[credit["scenario"] == "baseline"].set_index("asset_id")["grade"]
    worst = loans[(loans["scenario"] == scenario) & (loans["ead_today"] > 0)].set_index("asset_id")["worst_grade"]
    both = pd.DataFrame({"today": today, "worst": worst}).dropna()
    if exclude:
        both = both[~both.index.isin(exclude)]
    return pd.crosstab(both["today"], both["worst"]).reindex(index=GRADES, columns=GRADES, fill_value=0)


def notches(from_grade: pd.Series, to_grade: pd.Series) -> pd.Series:
    """Grades moved: positive = downgrade."""
    order = {g: i for i, g in enumerate(GRADES)}
    return to_grade.map(order) - from_grade.map(order)


TODAY_CLIMATE = "today_climate"  # reference path: today's physical climate, no transition, for every year


def lifetime_credit(
    credit: pd.DataFrame, a: CreditAssumptions | None = None, transition: str = NONE, carbon_model: str = MEDIAN
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Expected credit loss over each loan's remaining life, as it amortises, for every scenario.

    Each year from today to maturity has an annual cost: the physical cost interpolated between today and
    the scenario's horizons (2030, 2050, 2080; held after the last), plus the transition cost evaluated
    on the NGFS five-year grid (``transition`` and ``carbon_model`` as for ``credit_metrics``, which
    produced ``credit``) and interpolated between those years. That cost gives the year's DSCR, grade,
    PD and LGD on the balance outstanding at the start of the year. The loan defaults in a year with
    that year's PD if it has survived so far:

        lifetime EL = sum over years of survival x PD x LGD x balance, discounted at the loan rate
        lifetime PD = 1 - product over years of (1 - PD)

    With ``a.loan_book == "constant"`` each loan is refinanced at maturity instead of repaid, so its balance
    stays at the original principal every year to ``CONSTANT_BOOK_END``. Defaulted loans are not replaced
    (a bank would not relend to a plant that failed or retired), so survival weighting still applies and the
    loss is capped at the loan.

    A reference path, ``TODAY_CLIMATE``, holds today's physical cost flat with no transition, so the
    difference is the loss due to climate change and transition.

    Returns ``(loans, years)``: one row per loan and scenario (lifetime EL and PD, worst grade, lowest
    DSCR, balance today), and one row per loan, scenario and year (balance, PD, expected loss that year).
    """
    a = a or CreditAssumptions()
    used = credit["ngfs_model"].dropna()
    if carbon_model == MEDIAN:  # the model credit_metrics resolved the median to
        carbon_model = str(used.iloc[0]) if len(used) else MODELS[0]
    af_asset = float(annuity_factor(a.discount_rate, a.asset_life_years))
    base = credit[credit["scenario"] == "baseline"].set_index("asset_id")
    loans = base.index.to_numpy()
    start = base["start_year"].to_numpy(dtype=float)
    tenor = base["tenor"].to_numpy(dtype=float)
    rate = base["rate"].to_numpy(dtype=float)
    principal = base["loan_amount"].to_numpy(dtype=float)
    service = base["debt_service"].to_numpy(dtype=float)
    ebitda = base["ebitda"].to_numpy(dtype=float)
    value = base["value"].to_numpy(dtype=float)
    constant = a.loan_book == "constant"
    last = CONSTANT_BOOK_END + 1 if constant else (int(np.ceil(np.nanmax(start + tenor))) if len(loans) else BASE_YEAR)
    years = np.arange(BASE_YEAR, max(last, BASE_YEAR + 1))
    elapsed = years[None, :] - start[:, None]
    if constant:  # refinanced at maturity: the full principal every year until default
        active = np.ones_like(elapsed, dtype=bool)
        balance = np.repeat(principal[:, None], len(years), axis=1)
    else:
        active = (elapsed >= 0) & (elapsed < tenor[:, None])
        balance = remaining_balance(principal[:, None], rate[:, None], tenor[:, None], elapsed) * active
    discount = (1 + rate[:, None]) ** -(years[None, :] - BASE_YEAR + 1)

    today_physical = base["climate_cost"].to_numpy(dtype=float)
    paths = {TODAY_CLIMATE: np.repeat(today_physical[:, None], len(years), axis=1)}
    carbon_path = _transition_path(base, a, transition, carbon_model, years)
    for scenario in [s for s in credit["scenario"].unique() if s != "baseline"]:
        rows = credit[credit["scenario"] == scenario]
        anchors = sorted(int(h) for h in rows["horizon"].unique())
        by_h = rows.pivot_table(index="asset_id", columns="horizon", values="climate_cost").reindex(loans)
        xs = np.array([BASE_YEAR, *anchors], dtype=float)
        ys = np.column_stack([today_physical, *(by_h[str(h)].to_numpy(dtype=float) for h in anchors)])
        physical = np.vstack([np.interp(years, xs, ys[i]) for i in range(len(loans))])
        paths[scenario] = physical + carbon_path

    loan_rows, year_rows = [], []
    order = {g: i for i, g in enumerate(GRADES)}
    for scenario, cost in paths.items():
        dscr = np.where(active, (ebitda[:, None] - cost) / service[:, None], np.nan)
        grades, pds = grade_for(np.nan_to_num(dscr, nan=np.inf))
        pds = np.where(active, pds, 0.0)
        adj = value[:, None] - np.minimum(cost * af_asset, value[:, None])
        with np.errstate(divide="ignore", invalid="ignore"):
            lgd = np.clip(1 - a.recovery_rate * adj / balance, a.lgd_floor, a.lgd_cap)
        lgd = np.where(active, lgd, 0.0)
        survival = np.cumprod(np.column_stack([np.ones(len(loans)), 1 - pds[:, :-1]]), axis=1)
        el_year = survival * pds * lgd * balance
        worst = [
            max((g for g, on in zip(gr, act) if on), key=order.get, default=None) for gr, act in zip(grades, active)
        ]
        loan_rows.append(
            pd.DataFrame(
                {
                    "asset_id": loans,
                    "scenario": scenario,
                    "ead_today": balance[:, 0] if len(years) else 0.0,
                    "maturity": start + tenor,
                    "lifetime_el": (el_year * discount).sum(axis=1),
                    "lifetime_pd": 1 - np.prod(1 - pds, axis=1),
                    "min_dscr": np.nanmin(np.where(active, dscr, np.inf), axis=1),
                    "worst_grade": worst,
                }
            )
        )
        year_rows.append(
            pd.DataFrame(
                {
                    "asset_id": np.repeat(loans, len(years)),
                    "scenario": scenario,
                    "year": np.tile(years, len(loans)),
                    "ead": balance.ravel(),
                    "pd": pds.ravel(),
                    "el": el_year.ravel(),
                }
            )
        )
    return pd.concat(loan_rows, ignore_index=True), pd.concat(year_rows, ignore_index=True)


def _transition_path(
    base: pd.DataFrame, a: CreditAssumptions, transition: str, carbon_model: str, years: np.ndarray
) -> np.ndarray:
    """Transition cost per loan (rows) and year (columns), from the NGFS five-year grid."""
    if transition == NONE or not len(years):
        return np.zeros((len(base), len(years)))
    grid = np.arange(BASE_YEAR, max(int(years[-1]), BASE_YEAR) + 5, 5)
    frames = []
    for year in grid:
        f = base.reset_index().copy()
        f["scenario"], f["horizon"] = "path", str(int(year))
        frames.append(f)
    path = pd.concat(frames, ignore_index=True)
    _add_transition(path, a, transition, carbon_model)
    costs = path.pivot_table(index="asset_id", columns="horizon", values="transition_cost").reindex(base.index)
    values = costs[[str(int(y)) for y in grid]].to_numpy(dtype=float, copy=True)
    values[:, 0] = 0.0  # today carries no transition cost, as in the snapshot view; NGFS paths start after
    return np.vstack([np.interp(years, grid, row) for row in values])


def portfolio_lifetime(loans: pd.DataFrame, exclude: set[str] | None = None) -> pd.DataFrame:
    """Lifetime expected loss per scenario, in money and in bps of today's exposure."""
    if exclude:
        loans = loans[~loans["asset_id"].isin(exclude)]
    g = loans.groupby("scenario", sort=False)
    out = pd.DataFrame(
        {
            "ead_today": g["ead_today"].sum(),
            "lifetime_el": g["lifetime_el"].sum(),
            # Exposure-weighted probability that a loan defaults before it is repaid.
            "lifetime_pd": g.apply(lambda d: _weighted(d["lifetime_pd"], d["ead_today"]), include_groups=False),
            "loans": g["asset_id"].size(),
        }
    )
    out["lifetime_el_bps"] = out["lifetime_el"] / out["ead_today"].where(out["ead_today"] > 0) * 1e4
    return out.reset_index()
