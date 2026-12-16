"""Tropical cyclone wind: IRIS hazard, CLIMADA regional damage functions.

* **Hazard.** IRIS (Sparks & Toumi, 2024) peak wind speeds (m/s) for return
  periods from 10 to 1000 years on a 0.1° grid, for today (2010) and for 2050
  under each SSP. Cells with no cyclone activity are empty (no wind risk).
  IRIS projects to 2050 only: 2030 is interpolated between today and 2050, and
  2080 is held at the 2050 level, which understates 2080.
* **Vulnerability.** Eberenz, Lüthi & Bresch (2021), *Regional tropical
  cyclone impact functions*, NHESS 21: damage = v^3 / (1 + v^3) with
  v = max(V - 25.7, 0) / (V_half - 25.7). V_half is calibrated per ocean basin
  (RMSF calibration, Table A2); outside the nine basins the global calibration
  is used. The paper's second calibration (TDR) sets the vulnerability band.
  The functions were calibrated on aggregate economic losses, dominated by
  housing, so they likely overstate damage to engineered plants.
"""

from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd

from ..config import REFERENCE_DIR
from .base import HazardMember

WIND = "cyclone_wind"
PREFIX = "wind/iris/v1"
RETURN_PERIODS: tuple[float, ...] = (
    10,
    20,
    30,
    40,
    50,
    60,
    70,
    80,
    90,
    100,
    200,
    300,
    400,
    500,
    600,
    700,
    800,
    900,
    1000,
)
V_THRESHOLD = 25.7  # m/s
IRIS_YEAR = 2050

# Countries in each calibration basin (Eberenz et al. 2021, Table A1), by Natural Earth country name.
BASINS: dict[str, tuple[str, ...]] = {
    "NA1": (
        "Mexico",
        "Cuba",
        "Jamaica",
        "Haiti",
        "Dominican Rep.",
        "Bahamas",
        "Belize",
        "Guatemala",
        "Honduras",
        "El Salvador",
        "Nicaragua",
        "Costa Rica",
        "Panama",
        "Puerto Rico",
        "Trinidad and Tobago",
    ),
    "NA2": ("United States of America", "Canada"),
    "NI": ("India", "Bangladesh", "Myanmar", "Sri Lanka", "Pakistan", "Oman"),
    "OC": ("Australia", "New Zealand", "Fiji", "Papua New Guinea", "Vanuatu", "Solomon Is.", "New Caledonia"),
    "SI": ("Madagascar", "Mozambique"),
    "WP1": ("Vietnam", "Cambodia", "Laos", "Thailand"),
    "WP2": ("Philippines",),
    "WP3": ("China",),
    "WP4": ("Japan", "South Korea", "North Korea", "Taiwan"),
}
GLOBAL_ROW = "Global calibration"


@lru_cache(maxsize=1)
def _v_half() -> dict[str, tuple[float, float]]:
    """(RMSF calibration, TDR calibration) half-damage speeds per basin (Table A2, columns b and c)."""
    table = pd.read_csv(REFERENCE_DIR / "eberenz_tc_impact_functions.csv").set_index("region")
    return {
        region: (float(table.at[region, "vhalf_b"]), float(table.at[region, "vhalf_c"]))
        for region in [*BASINS, GLOBAL_ROW]
    }


def v_half_for(country: str | None, variant: str = "mean") -> tuple[float, str]:
    """Half-damage wind speed (m/s) and the basin it comes from.

    ``mean``: the RMSF calibration. ``low`` / ``high`` (less / more damage): the slower or faster of the
    paper's two calibrations (RMSF and TDR), which gives the vulnerability band a published spread.
    """
    for basin, countries in BASINS.items():
        if country in countries:
            key = basin
            break
    else:
        key, basin = GLOBAL_ROW, "global"
    rmsf, tdr = _v_half()[key]
    if variant == "low":
        return max(rmsf, tdr), basin
    if variant == "high":
        return min(rmsf, tdr), basin
    return rmsf, basin


def damage_fraction(speed: np.ndarray, v_half: float) -> np.ndarray:
    speed = np.nan_to_num(np.asarray(speed, dtype=float), nan=0.0)
    v = np.clip(speed - V_THRESHOLD, 0, None) / (v_half - V_THRESHOLD)
    return v**3 / (1 + v**3)


def wind_members(scenario_ids: list[str]) -> list[HazardMember]:
    members = [HazardMember(WIND, "baseline", "baseline", "IRIS", f"{PREFIX}/max_speed_historical_2010")]
    members += [
        HazardMember(WIND, sid, str(IRIS_YEAR), "IRIS", f"{PREFIX}/max_speed_{sid}_{IRIS_YEAR}")
        for sid in scenario_ids
        if sid != "baseline"
    ]
    return members


def speeds_for_horizon(base: np.ndarray, fut2050: np.ndarray, year: int) -> np.ndarray:
    """Wind speeds for a horizon: linear between 2010 and 2050, held at 2050 afterwards."""
    base = np.nan_to_num(base, nan=0.0)
    fut = np.nan_to_num(fut2050, nan=0.0)
    w = np.clip((year - 2010) / (IRIS_YEAR - 2010), 0, 1)
    return base + w * (fut - base)
