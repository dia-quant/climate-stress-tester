"""Transition risk: carbon cost on plant earnings, by NGFS-style scenario.

Annual carbon cost = emissions x carbon price x (1 - pass-through to tariffs).

* **Emissions.** ``annual_emissions_t`` where the portfolio gives it; otherwise,
  for power plants, generation (capacity x capacity factor x 8760 h) x a fuel
  emission factor. Other assets without the column have no transition cost.
* **Carbon price.** ``CARBON_PRICE_PATHS`` are *illustrative* paths shaped like
  the NGFS scenario families (Phase IV/V), in USD per tonne of CO2. They are not
  NGFS data: replace them with values from the NGFS Scenario Explorer for the
  region and model of interest, converted to the portfolio currency.
* **Pass-through.** Share of the carbon cost recovered through tariffs (for
  example under cost-plus power purchase agreements). The rest hits EBITDA.

Today (the baseline) carries no carbon price.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

# Approximate direct CO2 emission factors, tCO2 per MWh generated (fleet-average order of magnitude).
EMISSION_FACTORS = {"Coal": 1.00, "Oil": 0.75, "Gas": 0.40, "Nuclear": 0.0, "default": 0.0}

NONE = "none"
# Illustrative carbon price paths, USD/tCO2, shaped like the NGFS scenario families.
CARBON_PRICE_PATHS: dict[str, dict[int, float]] = {
    "current_policies": {2030: 5, 2050: 10, 2080: 15},
    "ndcs": {2030: 30, 2050: 70, 2080: 110},
    "delayed_transition": {2030: 10, 2050: 350, 2080: 500},
    "below_2c": {2030: 60, 2050: 200, 2080: 350},
    "net_zero_2050": {2030: 150, 2050: 400, 2080: 600},
}
TRANSITION_NAMES = {
    NONE: "No Transition Scenario",
    "current_policies": "NGFS-Style Current Policies",
    "ndcs": "NGFS-Style NDCs",
    "delayed_transition": "NGFS-Style Delayed Transition",
    "below_2c": "NGFS-Style Below 2 °C",
    "net_zero_2050": "NGFS-Style Net Zero 2050",
}


def carbon_price(scenario: str, horizon: str) -> float:
    """Carbon price for a horizon ("baseline" = today = no price)."""
    if scenario == NONE or horizon == "baseline":
        return 0.0
    path = CARBON_PRICE_PATHS[scenario]
    years = np.array(sorted(path))
    return float(np.interp(int(horizon), years, [path[y] for y in years]))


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
