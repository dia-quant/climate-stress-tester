"""Flood depth-damage functions.

We use the JRC global flood depth-damage functions (Huizinga, de Moel &
Szewczyk, 2017, *Global flood depth-damage functions*, EUR 28552 EN), which give
the damaged fraction of an asset's value at depths from 0 to 6 m for six
continents and several asset classes. The table in
``data/reference/jrc_depth_damage.csv`` is the tidy version published by the
OS-Climate physrisk project (Apache-2.0).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache, lru_cache

import numpy as np
import pandas as pd

from .config import REFERENCE_DIR
from .regions import GLOBAL, JRC_REGIONS

# Portfolio asset_type -> JRC "Type" column
ASSET_TYPES: dict[str, str] = {
    "residential": "Residential buildings",
    "commercial": "Commercial buildings",
    "industrial": "Industrial buildings",
    "transport": "Transport",
    "infrastructure": "Infrastructure roads",
    "agriculture": "Agriculture",
}


@dataclass(frozen=True)
class DamageCurve:
    asset_type: str
    region: str
    depths: np.ndarray  # metres, ascending
    fractions: np.ndarray  # damaged fraction of value, 0..1
    source_region: str  # region actually used (may be "Global" as a fallback)

    def __call__(self, depth: np.ndarray | float) -> np.ndarray:
        """Damage fraction for the given inundation depth(s) in metres.

        Dry locations (depth <= 0) take no damage, even where the curve's
        0 m point is positive (some North American curves include basement
        damage at ground level).
        """
        depth = np.asarray(depth, dtype=float)
        frac = np.interp(depth, self.depths, self.fractions, right=self.fractions[-1])
        return np.where(depth > 0, frac, 0.0)


@lru_cache(maxsize=1)
def _table() -> pd.DataFrame:
    raw = pd.read_csv(REFERENCE_DIR / "jrc_depth_damage.csv")
    raw = raw.rename(columns={"Type": "type", "Flood depth [m]": "depth"})
    regions = [*JRC_REGIONS, GLOBAL]
    long = raw.melt(
        id_vars=["type", "depth"],
        value_vars=[f"{r}_Mean" for r in regions],
        var_name="region",
        value_name="fraction",
    )
    long["region"] = long["region"].str.removesuffix("_Mean")
    return long.dropna(subset=["fraction"])


@cache
def get_curve(asset_type: str, region: str) -> DamageCurve:
    """Look up a curve, falling back to the global curve, then to the mean of
    all available continental curves for that asset class."""
    if asset_type not in ASSET_TYPES:
        raise ValueError(f"Unknown asset_type {asset_type!r}; expected one of {sorted(ASSET_TYPES)}")
    rows = _table()[_table()["type"] == ASSET_TYPES[asset_type]]

    for candidate in (region, GLOBAL):
        sel = rows[rows["region"] == candidate].sort_values("depth")
        if len(sel):
            return DamageCurve(asset_type, region, sel["depth"].to_numpy(), sel["fraction"].to_numpy(), candidate)

    mean = rows.groupby("depth")["fraction"].mean().sort_index()
    return DamageCurve(asset_type, region, mean.index.to_numpy(), mean.to_numpy(), "mean of regions")
