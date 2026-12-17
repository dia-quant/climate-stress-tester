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
5. **Grade and PD.** Average-year DSCR mapped to a grade on an *illustrative*
   master scale (``DSCR_SCALE``); replace it with your institution's own.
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
contribution margin and fixed costs = contribution - EBITDA today. The central case is the median
outcome across the three NGFS models. ``output_response`` says how a fuel's falling generation is shared
among plants: ``oldest_first`` (default) closes plants in order of commissioning year while the rest run
at today's output (by its place in its national fleet's age profile, ``transition.oldest_first_share``);
``uniform`` has every plant run less by the same share; ``fixed`` keeps today's
output, so the transition cost is the carbon cost alone. Other assets pay carbon on
``annual_emissions_t``.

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

# Illustrative master scale: minimum average-year DSCR for each grade, and a one-year PD.
# The grade labels are generic. Replace both with your institution's own scale.
DSCR_SCALE: tuple[tuple[str, float, float], ...] = (
    ("A", 2.00, 0.0010),
    ("BBB", 1.60, 0.0030),
    ("BB", 1.35, 0.0100),
    ("B", 1.15, 0.0350),
    ("CCC", 1.00, 0.1200),
    ("CC", -np.inf, 0.3000),
)
GRADES = tuple(g for g, _, _ in DSCR_SCALE)


@dataclass
class CreditAssumptions:
    """Defaults used where the portfolio has no column of the same name."""

    # Debt sizing where the portfolio gives no loan_amount: the lower of an LTV cap and the amount a
    # minimum DSCR can support, as in project finance. Every loan therefore starts bankable.
    ltv: float = 0.60
    sizing_dscr: float = 1.50
    loan_tenor_years: float = 20
    interest_rate: float = 0.085
    asset_life_years: float = 25  # horizon over which climate costs are capitalised
    discount_rate: float = 0.09
    insured_share: float = 0.0  # share of physical damage (flood, wind) covered by insurance
    # Share of carbon cost recovered through tariffs (e.g. "change in law" clauses in regulated PPAs).
    # Results are highly sensitive to it.
    carbon_pass_through: float = 0.75
    # How fossil plants follow their fuel's falling generation in the NGFS scenario (see OUTPUT_RESPONSES).
    output_response: str = "oldest_first"
    # Share of the climate-adjusted collateral value realised in a distressed sale. With the floor, typical
    # LGD lands near 20-25%, in line with published project-finance recovery studies.
    recovery_rate: float = 0.45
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
    book["ead"] = _column(pf, "loan_amount", np.minimum(pf["value"] * a.ltv, supportable))
    book["debt_service"] = book["ead"] / annuity_factor(book["rate"], book["tenor"])
    book["contribution"] = np.where(is_plant, revenue * by_fuel(a.contribution_margin), 0.0)
    book["lost_per_day"] = book["contribution"] / 365.0
    book["fuel"] = fuel.where(is_plant, None)
    book["capacity_mw"] = capacity
    book["commissioning_year"] = _commissioning_years(pf, is_plant)
    book["insured_share"] = _column(pf, "insured_share", a.insured_share).clip(0, 1)
    book["is_plant"] = is_plant
    book["emissions_t"] = annual_emissions(portfolio, cf)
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
    carbon = m["emissions_t"].to_numpy() * util * price * (1 - a.carbon_pass_through)
    if a.output_response != "fixed":
        contribution = m["contribution"].to_numpy()
        ebitda = m["ebitda"].to_numpy()
        fixed = np.clip(contribution - ebitda, 0, None)
        running = contribution * util - carbon - fixed
        # A plant closed by the fleet's decline, or one that cannot cover its fixed costs, is retired: it runs
        # at zero, emits nothing and loses today's whole EBITDA.
        is_plant = m["is_plant"].to_numpy(dtype=bool)
        retired = is_plant & ((running < 0) | (util <= 0))
        util = np.where(retired, 0.0, util)
        carbon = np.where(retired, 0.0, carbon)
        plant_cost = ebitda - np.maximum(running, 0.0)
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


def _add_transition(m: pd.DataFrame, a: CreditAssumptions, transition: str, carbon_model: str) -> None:
    """Transition columns. The median case takes, for each scenario and horizon, the NGFS model whose
    portfolio transition cost is the median of the three, so every plant follows the same model run."""
    if carbon_model != MEDIAN:
        parts = _transition_one(m, a, transition, carbon_model)
        chosen = np.full(len(m), carbon_model, dtype=object)
    else:
        runs = [_transition_one(m, a, transition, model) for model in MODELS]
        costs = pd.DataFrame({model: r["transition_cost"] for model, r in zip(MODELS, runs)})
        totals = costs.groupby([m["scenario"].to_numpy(), m["horizon"].to_numpy()]).transform("sum")
        order = np.argsort(totals.to_numpy(), axis=1, kind="stable")
        pick = order[:, len(MODELS) // 2]
        rows = np.arange(len(m))
        parts = {k: np.vstack([r[k] for r in runs])[pick, rows] for k in runs[0]}
        chosen = np.array(MODELS, dtype=object)[pick]
    for key, values in parts.items():
        m[key] = values
    m["ngfs_model"] = np.where(m["scenario"] == "baseline", None, chosen) if transition != NONE else None
    m["output_loss"] = m["transition_cost"] - m["carbon_cost"]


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
    module docstring), for each asset's country with ``carbon_model`` (by default the median
    outcome of the three NGFS models).
    Also returns no-climate reference columns (``ltv_pre``, ``dscr_pre``, ``grade_pre``) and
    the physical / transition split of the annual cost.
    """
    a = a or CreditAssumptions()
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
    m["ltv_pre"] = m["ead"] / m["value"]
    m["ltv"] = np.where(m["adj_value"] > 0, m["ead"] / m["adj_value"].clip(lower=1e-9), np.inf)
    m["dscr_pre"] = m["ebitda"] / m["debt_service"]
    m["dscr"] = (m["ebitda"] - m["total_cost"]) / m["debt_service"]
    m["dscr_event"] = (m["ebitda"] - m["event_cost"] - m["transition_cost"]) / m["debt_service"]
    m["grade_pre"], m["pd_pre"] = grade_for(m["dscr_pre"])
    m["grade"], m["pd"] = grade_for(m["dscr"])
    m["lgd"] = (1 - a.recovery_rate * m["adj_value"] / m["ead"]).clip(a.lgd_floor, a.lgd_cap)
    m["el"] = m["pd"] * m["lgd"] * m["ead"]
    keep = [
        "asset_id",
        "scenario",
        "horizon",
        "value",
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
        "fuel",
        "capacity_mw",
        "commissioning_year",
        "contribution",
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
        ead = g["ead"].sum()
        rows.append(
            {
                "scenario": scenario,
                "horizon": horizon,
                "ead": ead,
                "el": g["el"].sum(),
                "el_bps": g["el"].sum() / ead * 1e4 if ead else np.nan,
                "haircut_pct": g["haircut"].sum() / g["value"].sum() * 100,
                "bi_loss": g["bi_loss"].sum(),
                "physical_cost": g["climate_cost"].sum(),
                "transition_cost": g["transition_cost"].sum(),
                "carbon_cost": g["carbon_cost"].sum(),
                "output_loss": g["output_loss"].sum(),
                # Output of fossil plants relative to today, weighted by their contribution margin.
                "retired": int(g["retired"].sum()),
                "fossil_utilisation": _weighted(g["utilisation"], g["contribution"].where(g["fuel"].notna(), 0)),
                "event_breaches": int((g["dscr_event"] < 1.0).sum()),
                "dscr_below_1": int((g["dscr"] < 1.0).sum()),
                "ltv_above_80": int((g["ltv"] > 0.80).sum()),
                "loans": len(g),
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


def notches(from_grade: pd.Series, to_grade: pd.Series) -> pd.Series:
    """Grades moved: positive = downgrade."""
    order = {g: i for i, g in enumerate(GRADES)}
    return to_grade.map(order) - from_grade.map(order)
