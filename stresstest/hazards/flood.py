"""Riverine and coastal flood depths from WRI Aqueduct Floods v2.

Each dataset is a global 30 arc-second (~1 km) grid of inundation depth in
metres for nine return periods (2 to 1000 years).

* Riverine: one historical baseline (WATCH, 1980) plus five CMIP5 GCMs per
  RCP and horizon. The GCM spread is our uncertainty range.
* Coastal: one historical baseline plus three sea-level-rise percentiles
  (5th, 50th, 95th) per RCP and horizon. We use the variant that includes land
  subsidence ("wtsub"), which matters for many delta cities.

Reference: Ward, P.J. et al. (2020). Aqueduct Floods Methodology. WRI.
"""

from __future__ import annotations

from ..config import (
    COASTAL_SLR_PERCENTILES,
    FLOOD_RETURN_PERIODS,
    FUTURE_YEARS,
    RIVERINE_GCMS,
    SCENARIOS,
    Scenario,
)
from .base import HazardMember

PREFIX = "inundation/wri/v2"
RIVERINE = "riverine_flood"
COASTAL = "coastal_flood"
FLOOD_HAZARDS = (RIVERINE, COASTAL)
RETURN_PERIODS = FLOOD_RETURN_PERIODS
SUBSIDENCE = "wtsub"


def riverine_members(scenario: Scenario, horizon: str) -> list[HazardMember]:
    if scenario.rcp is None:
        return [
            HazardMember(
                RIVERINE,
                scenario.id,
                "baseline",
                "WATCH",
                f"{PREFIX}/inunriver_historical_000000000WATCH_1980",
            )
        ]
    return [
        HazardMember(
            RIVERINE,
            scenario.id,
            horizon,
            gcm.lstrip("0"),
            f"{PREFIX}/inunriver_{scenario.rcp}_{gcm}_{horizon}",
        )
        for gcm in RIVERINE_GCMS
    ]


def coastal_members(scenario: Scenario, horizon: str) -> list[HazardMember]:
    if scenario.rcp is None:
        return [
            HazardMember(
                COASTAL,
                scenario.id,
                "baseline",
                "hist",
                f"{PREFIX}/inuncoast_historical_{SUBSIDENCE}_hist_0",
            )
        ]
    return [
        HazardMember(
            COASTAL,
            scenario.id,
            horizon,
            member,
            f"{PREFIX}/inuncoast_{scenario.rcp}_{SUBSIDENCE}_{horizon}_0{suffix}",
        )
        for member, suffix in COASTAL_SLR_PERCENTILES.items()
    ]


def flood_members(
    scenario_ids: list[str] | None = None,
    years: tuple[int, ...] = FUTURE_YEARS,
) -> list[HazardMember]:
    """All flood datasets needed for the requested scenarios and years.

    The baseline is always included because every result is compared with it.
    """
    ids = scenario_ids or list(SCENARIOS)
    members: list[HazardMember] = []
    for sid in dict.fromkeys(["baseline", *ids]):
        scenario = SCENARIOS[sid]
        horizons = ["baseline"] if scenario.rcp is None else [str(y) for y in years]
        for horizon in horizons:
            members += riverine_members(scenario, horizon)
            members += coastal_members(scenario, horizon)
    return members
