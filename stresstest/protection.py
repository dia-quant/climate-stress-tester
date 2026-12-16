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
