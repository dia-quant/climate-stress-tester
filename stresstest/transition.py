"""Transition risk: carbon cost and lost output for fossil plants, under the NGFS Phase 5 scenarios.

Annual carbon cost = emissions x carbon price x (1 - pass-through to tariffs).

* **Emissions.** ``annual_emissions_t`` where the portfolio gives it; otherwise,
  for power plants, generation (capacity x capacity factor x 8760 h) x a fuel
  emission factor. Other assets without the column have no transition cost.
* **Carbon price.** NGFS Climate Scenarios Phase 5 (November 2024), variable
  ``Price|Carbon`` from the NGFS Scenario Explorer, in
  ``data/reference/ngfs_phase5_carbon_price.csv`` (rebuilt by
  ``scripts/fetch_ngfs.py``). Each asset takes its country's price
  where the table has that country (India) and the world price otherwise. The
  central path is the median of the three NGFS models (GCAM, MESSAGEix-GLOBIOM,
  REMIND-MAgPIE); a single model can be chosen instead. MESSAGEix-GLOBIOM reports
  South Asia rather than India, used as the proxy. Prices are converted from
  2010 to 2024 US dollars with the US consumer price index.
* **Pass-through.** Share of the carbon cost recovered through tariffs (for
  example under cost-plus power purchase agreements). The rest hits EBITDA.
* **Utilisation (volume risk).** As carbon prices rise, fossil plants run less and
  retire. The same NGFS model runs project electricity from unabated coal, gas and
  oil plants (``Secondary Energy|Electricity|<fuel>|w/o CCS``, in
  ``data/reference/ngfs_phase5_generation.csv``). A plant's utilisation in a horizon
  is that generation relative to 2025, for its fuel and region, from the same model
  as its carbon price. It is capped at 1: growth in a fuel's generation is served by
  new plants, and an existing plant is not assumed to run more than it does today.
* **Who closes.** By default the fleet's lost output is closed oldest first: each
  plant is placed in its national (or world) fleet by commissioning year, using the
  capacity-by-year profile of the WRI Global Power Plant Database
  (``data/reference/fleet_age_profile.csv``). When a fleet's output falls by a
  share c, the oldest c of its capacity closes; a plant keeps running at today's
  output if its cohort is newer than the cut, and a cohort straddling the cut
  shares it (``oldest_first_share``). A plant with no commissioning year gets the
  fleet average, its expected outcome when its place in the queue is unknown.

Today (the baseline) carries no carbon price: India has no economy-wide explicit
carbon price, and the NGFS paths are projections from 2025.
"""

from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd

from .config import REPO_ROOT

PRICE_TABLE = REPO_ROOT / "data" / "reference" / "ngfs_phase5_carbon_price.csv"
GENERATION_TABLE = REPO_ROOT / "data" / "reference" / "ngfs_phase5_generation.csv"
AGE_PROFILE = REPO_ROOT / "data" / "reference" / "fleet_age_profile.csv"
BASE_YEAR = 2025  # first NGFS projection year: utilisation is measured against it
MODELS = ("GCAM", "MESSAGEix-GLOBIOM", "REMIND-MAgPIE")
# US CPI-U annual averages (BLS): 2010 = 218.056, 2024 = 313.689.
USD2010_TO_USD2024 = 313.689 / 218.056
PRICE_UNIT = "USD (2024) per tCO2"
WORLD = "World"
MEDIAN = "median"

# Approximate direct CO2 emission factors, tCO2 per MWh generated (fleet-average order of magnitude).
EMISSION_FACTORS = {"Coal": 1.00, "Oil": 0.75, "Gas": 0.40, "Nuclear": 0.0, "default": 0.0}

NONE = "none"
# Ordered from least to most ambitious climate policy.
TRANSITION_NAMES = {
    NONE: "No Transition Scenario",
    "current_policies": "NGFS Current Policies",
    "ndcs": "NGFS NDCs",
    "fragmented_world": "NGFS Fragmented World",
    "delayed_transition": "NGFS Delayed Transition",
    "below_2c": "NGFS Below 2 °C",
    "low_demand": "NGFS Low Demand",
    "net_zero_2050": "NGFS Net Zero 2050",
}
CARBON_MODELS = {
    MEDIAN: "Median of NGFS Models",
    "GCAM": "GCAM",
    "MESSAGEix-GLOBIOM": "MESSAGEix-GLOBIOM",
    "REMIND-MAgPIE": "REMIND-MAgPIE",
}


@lru_cache(maxsize=1)
def price_table() -> pd.DataFrame:
    """NGFS carbon prices in 2024 USD per tonne, by region, scenario, model and year."""
    df = pd.read_csv(PRICE_TABLE, comment="#")
    df["price"] = df["price_usd2010_per_t"] * USD2010_TO_USD2024
    return df


@lru_cache(maxsize=1)
def price_regions() -> frozenset[str]:
    return frozenset(price_table()["region"])


def price_region(country: object) -> str:
    """NGFS region used for an asset's country: the country where the table has it, else the world."""
    return country if isinstance(country, str) and country in price_regions() else WORLD


@lru_cache(maxsize=512)
def carbon_price(scenario: str, horizon: str, region: str = WORLD, model: str = MEDIAN) -> float:
    """Carbon price (2024 USD/tCO2) for a horizon; "baseline" (today) and NONE carry no price."""
    if scenario == NONE or horizon == "baseline":
        return 0.0
    t = price_table()
    t = t[(t["scenario"] == scenario) & (t["region"] == price_region(region))]
    if t.empty:
        raise KeyError(f"No NGFS carbon price for {scenario} in {region}")
    year = int(horizon)

    def at(series: pd.DataFrame) -> float:
        series = series.sort_values("year")
        return float(np.interp(year, series["year"], series["price"]))

    by_model = {m: at(g) for m, g in t.groupby("model")}
    if model == MEDIAN:
        return float(np.median(list(by_model.values())))
    return by_model[model]


@lru_cache(maxsize=1)
def generation_table() -> pd.DataFrame:
    """NGFS electricity from unabated fossil plants (EJ a year), by region, scenario, model, fuel and year."""
    return pd.read_csv(GENERATION_TABLE, comment="#")


@lru_cache(maxsize=1)
def generation_fuels() -> frozenset[str]:
    return frozenset(generation_table()["fuel"])


@lru_cache(maxsize=2048)
def utilisation(scenario: str, horizon: str, region: str, fuel: object, model: str) -> float:
    """Output of an existing plant relative to today, 0 to 1, for one NGFS model.

    The fuel's unabated generation in the horizon year relative to 2025, in the plant's region. Today,
    no scenario, and fuels NGFS does not project (nuclear, other) stay at 1.
    """
    if scenario == NONE or horizon == "baseline" or fuel not in generation_fuels():
        return 1.0
    t = generation_table()
    sel = (t["scenario"] == scenario) & (t["region"] == price_region(region))
    t = t[sel & (t["model"] == model) & (t["fuel"] == fuel)].sort_values("year")
    if t.empty:
        raise KeyError(f"No NGFS generation for {fuel} in {region}, {scenario}, {model}")
    base = float(np.interp(BASE_YEAR, t["year"], t["generation_ej"]))
    if base <= 0:
        return 1.0
    now = float(np.interp(int(horizon), t["year"], t["generation_ej"]))
    return float(np.clip(now / base, 0.0, 1.0))


@lru_cache(maxsize=1)
def age_profile() -> pd.DataFrame:
    """Fossil capacity (MW) by commissioning year, per NGFS region and fuel (WRI GPPD)."""
    return pd.read_csv(AGE_PROFILE, comment="#")


@lru_cache(maxsize=4096)
def fleet_position(region: str, fuel: object, year: float) -> tuple[float, float] | None:
    """Share of the fleet's capacity commissioned before the plant's year, and up to and including it.

    ``None`` where the fleet or the plant's year is unknown.
    """
    if fuel is None or year is None or not np.isfinite(year):
        return None
    t = age_profile()
    t = t[(t["region"] == price_region(region)) & (t["fuel"] == fuel)]
    total = float(t["capacity_mw"].sum())
    if total <= 0:
        return None
    y = int(year)
    before = float(t.loc[t["commissioning_year"] < y, "capacity_mw"].sum()) / total
    through = float(t.loc[t["commissioning_year"] <= y, "capacity_mw"].sum()) / total
    return before, through


def oldest_first_share(fleet_utilisation: float, position: tuple[float, float] | None) -> float:
    """Output a plant keeps when its fleet falls to ``fleet_utilisation`` and closes oldest first.

    The fleet closes its oldest (1 - u) of capacity. A plant whose cohort lies entirely before the cut
    closes (0), one entirely after it runs at today's output (1), and a cohort straddling the cut keeps
    the share of it beyond the cut. Unknown position: the fleet average.
    """
    u = float(np.clip(fleet_utilisation, 0.0, 1.0))
    if position is None or u in (0.0, 1.0):
        return u
    before, through = position
    cut = 1.0 - u
    if through <= before:  # a cohort with no capacity in the profile: a point in the queue
        return 1.0 if before >= cut else 0.0
    return float(np.clip((through - cut) / (through - before), 0.0, 1.0))


def annual_emissions(portfolio: pd.DataFrame, capacity_factor: pd.Series) -> pd.Series:
    """tCO2 a year per asset (``annual_emissions_t`` column overrides the plant estimate)."""
    pf = portfolio.set_index("asset_id")
    fuel = pf["fuel"].fillna("default") if "fuel" in pf.columns else pd.Series("default", index=pf.index)
    factor = fuel.map(lambda f: EMISSION_FACTORS.get(f, EMISSION_FACTORS["default"])).astype(float)
    capacity = pd.to_numeric(pf.get("capacity_mw", pd.Series(np.nan, index=pf.index)), errors="coerce").fillna(0)
    estimate = capacity * capacity_factor.reindex(pf.index).fillna(0) * 8760.0 * factor
    if "annual_emissions_t" in pf.columns:
        given = pd.to_numeric(pf["annual_emissions_t"], errors="coerce")
        return given.fillna(estimate)
    return estimate
