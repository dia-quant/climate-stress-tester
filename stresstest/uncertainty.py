"""Summarise ensemble members into low / central / high estimates.

* Riverine flood members are climate models (GCMs); we take the 10th, 50th and
  90th percentiles across them.
* Coastal flood members are already sea-level-rise percentiles (p05, p50,
  p95); we use them directly.

When hazards or assets are added together we add like-for-like bands (low +
low, high + high). That assumes outcomes move together (comonotonic), so the
combined range is wider than a full joint simulation would give. For screening
that is the safer error.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

BANDS = ("low", "central", "high")
ENSEMBLE_PERCENTILES = {"low": 10, "central": 50, "high": 90}
NAMED_PERCENTILES = {"low": "p05", "central": "p50", "high": "p95"}


def _bands(group: pd.Series) -> pd.Series:
    members = group.index.get_level_values("member")
    if set(NAMED_PERCENTILES.values()) <= set(members):
        lookup = dict(zip(members, group.to_numpy()))
        return pd.Series({band: lookup[name] for band, name in NAMED_PERCENTILES.items()})
    values = group.to_numpy()
    return pd.Series({band: float(np.percentile(values, q)) for band, q in ENSEMBLE_PERCENTILES.items()})


def summarise(results: pd.DataFrame, value_col: str = "eal") -> pd.DataFrame:
    """Collapse members to bands.

    Input: one row per ``asset_id, hazard, scenario, horizon, member``.
    Output: one row per ``asset_id, hazard, scenario, horizon`` with columns
    ``low, central, high``.
    """
    keys = ["asset_id", "hazard", "scenario", "horizon"]
    series = results.set_index([*keys, "member"])[value_col]
    out = series.groupby(level=keys, sort=False).apply(_bands).unstack()
    return out[list(BANDS)].reset_index()


def add_total(summary: pd.DataFrame, name: str = "total") -> pd.DataFrame:
    """Append a row per asset/scenario/horizon summing all hazards band-wise."""
    keys = ["asset_id", "scenario", "horizon"]
    total = summary.groupby(keys, as_index=False, sort=False)[list(BANDS)].sum()
    total["hazard"] = name
    return pd.concat([summary, total[summary.columns]], ignore_index=True)
