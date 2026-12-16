"""Chronic heat: labour productivity and cooling demand.

Two OS-Climate indicators, both computed per CMIP6 climate model with that
model's own historical run (2005), so changes are model-consistent and model
bias cancels out:

* **Work hours lost** (``mean_work_loss_{low,medium,high}``): the share of
  working hours lost to heat stress for light, moderate and heavy work,
  derived from wet-bulb globe temperature. Available for 2030 and 2050.
  The indicator assumes heat exposure as experienced outdoors or in
  un-cooled buildings, so it overstates losses for air-conditioned sites.
* **Cooling degree days** above 18 °C (``cooling_degree_days``): a standard
  proxy for cooling energy demand. Available to 2080.

Both are on a 0.25° (~25 km) grid, much coarser than the flood data.
"""

from __future__ import annotations

from ..config import FUTURE_YEARS, SCENARIOS
from .base import HazardMember

PREFIX = "chronic_heat/osc"
WORK_LOSS = "heat_work_loss"
COOLING = "heat_cooling_degree_days"
HEAT_HAZARDS = (WORK_LOSS, COOLING)

WORK_LOSS_GCMS = ("ACCESS-CM2", "CMCC-ESM2", "CNRM-CM6-1", "MIROC6", "MPI-ESM1-2-LR", "NorESM2-MM")
WORK_LOSS_YEARS = (2030, 2050)
COOLING_GCMS = ("ACCESS-CM2", "CNRM-CM6-1", "EC-Earth3", "GFDL-ESM4", "MRI-ESM2-0", "TaiESM1")
COOLING_YEARS = (2030, 2050, 2080)
COOLING_THRESHOLD_INDEX = 0  # thresholds on the grid are 18, 22, 24 °C; 18 °C is the convention
HISTORICAL = "historical_2005"

WORK_INTENSITIES = ("low", "medium", "high")
# Default work intensity by asset type (ISO 7243 metabolic classes, roughly:
# office ~200 W, industrial ~300 W, outdoor manual ~400 W). Residential assets
# have no workforce.
DEFAULT_INTENSITY = {
    "residential": None,
    "commercial": "low",
    "industrial": "medium",
    "transport": "medium",
    "infrastructure": "high",
    "agriculture": "high",
}


def _ssp(scenario_id: str) -> str:
    # Our scenario ids are already CMIP6 SSP names.
    return scenario_id


def work_loss_members(intensity: str, scenario_ids: list[str], years: tuple[int, ...]) -> list[HazardMember]:
    hazard = f"{WORK_LOSS}_{intensity}"
    members = [
        HazardMember(hazard, "baseline", "baseline", gcm, f"{PREFIX}/v2/mean_work_loss_{intensity}_{gcm}_{HISTORICAL}")
        for gcm in WORK_LOSS_GCMS
    ]
    for sid in scenario_ids:
        for year in (y for y in years if y in WORK_LOSS_YEARS):
            members += [
                HazardMember(
                    hazard,
                    sid,
                    str(year),
                    gcm,
                    f"{PREFIX}/v2/mean_work_loss_{intensity}_{gcm}_{_ssp(sid)}_{year}",
                )
                for gcm in WORK_LOSS_GCMS
            ]
    return members


def cooling_members(scenario_ids: list[str], years: tuple[int, ...]) -> list[HazardMember]:
    members = [
        HazardMember(COOLING, "baseline", "baseline", gcm, f"{PREFIX}/v3/cooling_degree_days_{gcm}_{HISTORICAL}")
        for gcm in COOLING_GCMS
    ]
    for sid in scenario_ids:
        for year in (y for y in years if y in COOLING_YEARS):
            members += [
                HazardMember(COOLING, sid, str(year), gcm, f"{PREFIX}/v3/cooling_degree_days_{gcm}_{_ssp(sid)}_{year}")
                for gcm in COOLING_GCMS
            ]
    return members


def heat_members(
    intensities: set[str],
    scenario_ids: list[str] | None = None,
    years: tuple[int, ...] = FUTURE_YEARS,
) -> list[HazardMember]:
    """All heat datasets for the requested work intensities, scenarios and years."""
    ids = [s for s in (scenario_ids or list(SCENARIOS)) if s != "baseline"]
    members = cooling_members(ids, years)
    for intensity in sorted(intensities):
        members += work_loss_members(intensity, ids, years)
    return members
