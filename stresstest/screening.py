"""Screening scores for hazards without a damage model: wildfire and hail.

These are glanceable levels (Very Low to Very High) for review, not money: no
published damage function links them to thermal power plants, so they stay out
of loss and credit figures.

Data: Jupiter Intelligence indicators in the OS-Climate public bucket (0.25°,
SSP1-2.6 and SSP5-8.5, 2020-2100). Check the licence terms before commercial use.

* Wildfire: annual probability of wildfire in the grid cell (0-1).
* Hail: days a year with hailstones of 5 cm or more.

Scores are shown for today (2020) and for 2050 under SSP5-8.5, the only high
scenario these indicators provide.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .cache import PointCache, ProgressCallback
from .hazards.base import HazardMember, sample_members

LEVELS = ("Very Low", "Low", "Medium", "High", "Very High")
SCREENS = {
    # key: (title, dataset template, level edges (lower bounds of Low..Very High), unit format)
    "wildfire": ("Wildfire", "fire/jupiter/v1/fire_probability_{period}", (0.05, 0.15, 0.30, 0.50), "{:.0%}"),
    "hail": ("Hail (≥ 5 cm)", "hail/jupiter/v1/days_above_5cm_{period}", (0.05, 0.25, 0.75, 1.50), "{:.1f} d/yr"),
}
PERIODS = {"today": "ssp585_2020", "2050": "ssp585_2050"}


def level(value: float, edges: tuple[float, ...]) -> int:
    """0 (Very Low) .. 4 (Very High); NaN counts as Very Low (no data usually means no hazard)."""
    if value is None or np.isnan(value):
        return 0
    return int(np.searchsorted(np.asarray(edges), value, side="right"))


def screening(cache: PointCache, portfolio: pd.DataFrame, progress: ProgressCallback | None = None) -> pd.DataFrame:
    """Scores per asset: ``asset_id, screen, period, value, level, label``."""
    members = [
        HazardMember(key, period, period, "jupiter", template.format(period=code))
        for key, (_, template, _, _) in SCREENS.items()
        for period, code in PERIODS.items()
    ]
    samples = sample_members(cache, members, portfolio, progress=progress)
    rows = []
    for r in samples.itertuples(index=False):
        title, _, edges, fmt = SCREENS[r.hazard]
        lv = level(r.value, edges)
        value = float(r.value) if not np.isnan(r.value) else 0.0
        rows.append((r.asset_id, r.hazard, r.horizon, value, lv, f"{LEVELS[lv]} ({fmt.format(value)})"))
    return pd.DataFrame(rows, columns=["asset_id", "screen", "period", "value", "level", "label"])
