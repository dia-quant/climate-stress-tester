"""Default flood protection standards from FLOPROS.

FLOPROS (Scussolini et al., 2016, *FLOPROS: an evolving global database of
flood protection standards*, NHESS 16) estimates, for every location, the
return period up to which flood defences protect it. The OS-Climate mirror
gives a minimum and maximum estimate for riverine and coastal flooding on a
1 arc-minute grid.

Ignoring protection badly overstates losses in well-defended places such as the
Netherlands, so by default we apply the *minimum* FLOPROS estimate (the more
conservative choice). A value in the portfolio's ``flood_protection_rp`` column
always takes precedence, for both flood types.
"""

from __future__ import annotations

from typing import Literal

import numpy as np
import pandas as pd

from .cache import PointCache
from .hazards.flood import COASTAL, RIVERINE

ProtectionMode = Literal["flopros_min", "flopros_max", "none"]
PROTECTION_MODES: dict[str, str] = {
    "flopros_min": "FLOPROS minimum estimate (conservative)",
    "flopros_max": "FLOPROS maximum estimate (optimistic)",
    "none": "No flood defences",
}
FLOPROS_DATASETS = {
    RIVERINE: "inundation/flopros_riverine/v1/flood_sop/sop",
    COASTAL: "inundation/flopros_coastal/v1/flood_sop/sop",
}


def protection_table(cache: PointCache, portfolio: pd.DataFrame, mode: ProtectionMode = "flopros_min") -> pd.DataFrame:
    """Protection standard per asset and flood type.

    Returns columns ``asset_id, hazard, protection_rp, protection_source``;
    ``protection_rp`` is NaN where no protection is assumed.
    """
    if mode not in PROTECTION_MODES:
        raise ValueError(f"Unknown protection mode {mode!r}")

    rows = []
    defaults: dict[str, np.ndarray] = {}
    if mode != "none":
        idx = 0 if mode == "flopros_min" else 1
        datasets = list(FLOPROS_DATASETS.values())
        cache.ensure(datasets, portfolio["lat"], portfolio["lon"])
        values = cache.lookup(datasets, portfolio["lat"], portfolio["lon"])
        values = values[values["idx"] == idx]
        lats, lons = PointCache._round(portfolio["lat"]), PointCache._round(portfolio["lon"])
        for hazard, ds in FLOPROS_DATASETS.items():
            sel = values[values["dataset"] == ds].set_index(["lat", "lon"])["value"]
            defaults[hazard] = np.array([sel.get((la, lo), np.nan) for la, lo in zip(lats, lons)])

    override = portfolio["flood_protection_rp"].to_numpy(dtype=float)
    for hazard in (RIVERINE, COASTAL):
        default = defaults.get(hazard, np.full(len(portfolio), np.nan))
        for i, asset_id in enumerate(portfolio["asset_id"]):
            if not np.isnan(override[i]):
                rows.append((asset_id, hazard, override[i], "portfolio"))
            elif not np.isnan(default[i]) and default[i] > 0:
                rows.append((asset_id, hazard, float(default[i]), mode))
            else:
                rows.append((asset_id, hazard, np.nan, "none"))
    return pd.DataFrame(rows, columns=["asset_id", "hazard", "protection_rp", "protection_source"])


# Which depth curve a defence's design height is read from, per flood type.
#   "baseline": the historical run. Coastal baseline and projections come from
#               the same model chain, so their difference is a climate signal.
#   "first_future": the same climate model's earliest projection (2030).
#               Riverine projections come from GCMs, but the riverine baseline
#               comes from observed weather (WATCH). Comparing the two would
#               read each GCM's bias as climate change, so each GCM is
#               compared only with itself. This ignores change before 2030.
PROTECTION_ANCHOR = {COASTAL: "baseline", RIVERINE: "first_future"}


def _anchor_key(row: tuple, anchor: str, first_horizon: dict[str, str]) -> tuple | None:
    asset, hazard, scenario, horizon, member = row
    if scenario == "baseline":
        return None
    if anchor == "baseline":
        return (asset, hazard, "baseline")
    first = first_horizon.get(scenario)
    if first is None or horizon == first:
        return None  # the anchor itself: defences meet their design standard
    return (asset, hazard, scenario, first, member)


def effective_protection(
    depths: pd.DataFrame,
    protection: pd.DataFrame,
    return_periods: tuple[float, ...],
    dynamic: bool = True,
) -> np.ndarray:
    """Protection standard (return period) for every row of a depth table.

    A defence is built to a *height*, not a return period. With ``dynamic``
    on, we read the flood depth at the design standard from the anchor curve
    (see ``PROTECTION_ANCHOR``) and ask which future event first exceeds that
    depth. If the 100-year flood used to reach 1.2 m and by 2080 a 1.2 m flood
    comes every 30 years, the defence now protects to 30 years.

    The standard is kept as is when the design depth cannot be inferred: the
    standard lies beyond the 1000-year grid, or the anchor curve is dry at the
    design event.
    """
    rp = np.asarray(return_periods, dtype=float)
    log_rp = np.log(rp)
    cols = list(return_periods)
    prot = protection.set_index(["asset_id", "hazard"])["protection_rp"]
    standard = np.array([prot.get((a, h), np.nan) for a, h in zip(depths["asset_id"], depths["hazard"])], dtype=float)
    if not dynamic:
        return standard

    values = np.clip(np.nan_to_num(depths[cols].to_numpy(dtype=float), nan=0.0), 0.0, None)
    keys = list(depths[["asset_id", "hazard", "scenario", "horizon", "member"]].itertuples(index=False, name=None))
    curves: dict[tuple, np.ndarray] = {}
    for k, v in zip(keys, values):
        curves[k] = v
        if k[2] == "baseline":
            curves[k[:3]] = v
    future = depths.loc[depths["scenario"] != "baseline", ["scenario", "horizon"]].drop_duplicates()
    first_horizon = future.groupby("scenario")["horizon"].min().to_dict()

    out = standard.copy()
    for i, k in enumerate(keys):
        design_rp = standard[i]
        if np.isnan(design_rp) or design_rp > rp[-1]:
            continue
        anchor_key = _anchor_key(k, PROTECTION_ANCHOR.get(k[1], "baseline"), first_horizon)
        if anchor_key is None or anchor_key not in curves:
            continue
        design_depth = np.interp(np.log(max(design_rp, rp[0])), log_rp, curves[anchor_key])
        if design_depth <= 0:
            continue
        current = np.maximum.accumulate(values[i])
        if current[0] >= design_depth:
            out[i] = rp[0]  # overtopped even by the most frequent event on the grid
        elif current[-1] < design_depth:
            out[i] = max(design_rp, rp[-1])  # never overtopped within the grid
        else:
            # First return period whose depth reaches the design depth; interpolate in log(RP).
            j = int(np.argmax(current >= design_depth))
            w = (design_depth - current[j - 1]) / (current[j] - current[j - 1])
            out[i] = float(np.exp(log_rp[j - 1] + w * (log_rp[j] - log_rp[j - 1])))
    return out
