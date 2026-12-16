"""Chronic downtime for thermal power plants: hot air and drought.

Follows the method of the WRI thermal power plant study (Luo et al., 2023,
doi:10.46830/wriwp.21.00060), as implemented by OS-Climate physrisk:

* **Air temperature.** A plant is designed for its local climate: its design
  temperature is the 90th percentile of daily mean temperature in the
  historical run of the *same* climate model. Each temperature band above it
  costs a published share of generation (gas turbines lose more than steam
  units); above 50 °C the plant shuts down. Expected downtime = time spent in
  each band x the share lost in that band.
* **Drought.** Freshwater-cooled steam units (coal, oil, nuclear) need river or
  lake water. Time spent
  in each band of 12-month SPEI (a standard drought index) costs a published
  share of generation, from nothing above SPEI -2 to a full shutdown at -3.6.
  Gas turbines are not affected, and nor are seawater- or dry-cooled units:
  the ``cooling`` column says which (seawater / freshwater / dry); where it is
  blank, plants within ``COASTAL_KM`` of the sea are taken as seawater-cooled.
  The drought index is relative to each location's own normal, so in deserts
  warming alone can push it to "extreme" most of the year: very high drought
  downtime is flagged for review rather than trusted.

Hazard data: OS-Climate indicators from NEX-GDDP-CMIP6, six climate models,
~25 km grid: days a year above 25-55 °C, and months a year below SPEI
thresholds. Results are expressed as equivalent full days of lost generation a
year, comparable with flood downtime.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .cache import PointCache, ProgressCallback
from .config import FUTURE_YEARS, SCENARIOS
from .hazards.base import HazardMember, sample_members
from .uncertainty import summarise

GCMS = ("ACCESS-CM2", "CNRM-CM6-1", "EC-Earth3", "GFDL-ESM4", "MRI-ESM2-0", "TaiESM1")
HISTORICAL = "historical_2005"
HEAT = "heat_derating"
DROUGHT = "drought"
CHRONIC_HAZARDS = (HEAT, DROUGHT)
CHRONIC_NAMES = {HEAT: "Heat (Output Loss)", DROUGHT: "Drought (Cooling Water)"}

COASTAL_KM = 10.0
COOLING_TYPES = ("seawater", "freshwater", "dry")

# Thresholds on the hazard grids, in array order.
AIR_THRESHOLDS_C = np.array([25.0, 30.0, 35.0, 40.0, 45.0, 50.0, 55.0])
SPEI_THRESHOLDS = np.array([0.0, -1.0, -1.5, -2.0, -2.5, -3.0, -3.6])

# WRI vulnerability factors: share of generation lost vs degrees above the design temperature.
AIR_CURVES = {
    "gas": (np.array([0, 10, 20, 30, 40, 50.0]), np.array([0, 0.1, 0.25, 0.5, 0.8, 1.0])),
    "steam": (np.array([0, 6, 12, 18, 24, 30, 198.0]), np.array([0, 0.02, 0.04, 0.08, 0.11, 0.15, 1.0])),
}
SHUTDOWN_AIR_C = 50.0
# Share of generation lost vs SPEI (steam units only).
DROUGHT_CURVE = (np.array([-3.6, -3.0, -2.5, -2.0, 0.0]), np.array([1.0, 0.2, 0.1, 0.0, 0.0]))


def turbine(fuel: object) -> str:
    return "gas" if str(fuel).strip().lower() == "gas" else "steam"


def _dataset(hazard: str, gcm: str, period: str) -> str:
    if hazard == HEAT:
        return f"chronic_heat/osc/v3/days_tas_above_{gcm}_{period}"
    return f"drought/osc/v2/months_spei12m_below_threshold_{gcm}_{period}/indicator"


def chronic_members(scenario_ids: list[str] | None = None, years: tuple[int, ...] = FUTURE_YEARS) -> list[HazardMember]:
    ids = [s for s in (scenario_ids or list(SCENARIOS)) if s != "baseline"]
    members = []
    for hazard in CHRONIC_HAZARDS:
        for gcm in GCMS:
            members.append(HazardMember(hazard, "baseline", "baseline", gcm, _dataset(hazard, gcm, HISTORICAL)))
            for sid in ids:
                for year in years:
                    members.append(HazardMember(hazard, sid, str(year), gcm, _dataset(hazard, gcm, f"{sid}_{year}")))
    return members


def _band_expectation(exceed: np.ndarray, impact: np.ndarray) -> float:
    """Expected share lost, given the share of the year beyond each threshold and the loss at each threshold.

    Bands between thresholds take the mean of their two edge losses; the last band takes its edge loss.
    """
    exceed = np.clip(exceed, 0, 1)
    prob = np.append(exceed[:-1] - exceed[1:], exceed[-1]).clip(min=0)
    edge = np.append((impact[:-1] + impact[1:]) / 2, impact[-1])
    return float(np.sum(prob * edge))


def heat_loss_share(hist_days: np.ndarray, days: np.ndarray, kind: str) -> float:
    """Expected share of annual generation lost to hot air (``days``: days a year above each threshold)."""
    cdf_hist = 1 - np.clip(hist_days / 365.0, 0, 1)
    design = float(np.interp(0.9, cdf_hist, AIR_THRESHOLDS_C))  # cdf_hist rises with temperature
    x, y = AIR_CURVES[kind]
    impact = np.where(
        AIR_THRESHOLDS_C > SHUTDOWN_AIR_C,
        1.0,
        np.where(AIR_THRESHOLDS_C < design, 0.0, np.interp(AIR_THRESHOLDS_C - design, x, y)),
    )
    return _band_expectation(days / 365.0, impact)


def cooling_types(plants: pd.DataFrame) -> pd.Series:
    """Cooling type per plant: the ``cooling`` column where given, else seawater if near the coast."""
    from .regions import distance_to_coast_km

    given = (
        plants["cooling"].astype("string").str.strip().str.lower()
        if "cooling" in plants.columns
        else pd.Series(pd.NA, index=plants.index, dtype="string")
    )
    inferred = [
        "seawater" if distance_to_coast_km(lat, lon) <= COASTAL_KM else "freshwater"
        for lat, lon in zip(plants["lat"], plants["lon"])
    ]
    out = given.where(given.isin(COOLING_TYPES), pd.Series(inferred, index=plants.index, dtype="string"))
    return pd.Series(out.astype(str).to_numpy(), index=plants["asset_id"].to_numpy())


def drought_loss_share(months: np.ndarray, kind: str, cooling: str = "freshwater") -> float:
    """Expected share of annual generation lost to drought (``months``: months a year below each SPEI)."""
    if kind == "gas" or cooling != "freshwater":
        return 0.0
    impact = np.interp(SPEI_THRESHOLDS, *DROUGHT_CURVE)
    return _band_expectation(months / 12.0, impact)


def plant_downtime(
    cache: PointCache,
    portfolio: pd.DataFrame,
    scenarios: list[str] | None = None,
    years: tuple[int, ...] = FUTURE_YEARS,
    progress: ProgressCallback | None = None,
) -> pd.DataFrame:
    """Chronic downtime bands for every power plant (assets with ``capacity_mw``).

    Returns ``asset_id, hazard, scenario, horizon, metric ("downtime_days"), low, central, high``.
    """
    cols = ["asset_id", "hazard", "scenario", "horizon", "metric", "low", "central", "high"]
    if "capacity_mw" not in portfolio.columns:
        return pd.DataFrame(columns=cols)
    plants = portfolio[portfolio["capacity_mw"].notna()]
    if plants.empty:
        return pd.DataFrame(columns=cols)

    members = chronic_members(scenarios, years)
    samples = sample_members(cache, members, plants, progress=progress)
    arrays = (
        samples.sort_values("idx")
        .groupby(["asset_id", "hazard", "scenario", "horizon", "member"])["value"]
        .apply(lambda v: np.nan_to_num(v.to_numpy(dtype=float)))
    )
    kinds = plants.set_index("asset_id")["fuel"].map(turbine) if "fuel" in plants else None
    cooling = cooling_types(plants)

    rows = []
    for (asset_id, hazard, scenario, horizon, member), values in arrays.items():
        kind = kinds.get(asset_id, "steam") if kinds is not None else "steam"
        if hazard == HEAT:
            hist = arrays.get((asset_id, hazard, "baseline", "baseline", member))
            if hist is None:
                continue
            share = heat_loss_share(hist, values, kind)
        else:
            share = drought_loss_share(values, kind, cooling.get(asset_id, "freshwater"))
        rows.append((asset_id, hazard, scenario, horizon, member, share * 365.0))
    members_df = pd.DataFrame(rows, columns=["asset_id", "hazard", "scenario", "horizon", "member", "downtime_days"])
    return summarise(members_df, ["downtime_days"])[cols]
