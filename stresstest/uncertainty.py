"""Uncertainty: ensemble bands and a breakdown by source.

**Climate band.** Each hazard has several ensemble members:

* Riverine flood: 5 climate models (GCMs). We take the 10th, 50th and 90th
  percentiles across them. With 5 members these are interpolated, so treat the
  band as "the spread of the models", not a calibrated interval.
* Coastal flood: 3 sea-level-rise percentiles (p05, p50, p95), used directly.

**Other sources.** Climate is not the largest source of uncertainty. The
engine re-runs the calculation with each other assumption at its low and high
setting while holding everything else at its central value:

* vulnerability: JRC damage curves at mean -/+ one standard deviation;
* protection: FLOPROS maximum vs minimum standard of protection.

The **combined** range adds the source deviations in quadrature (treating the
sources as independent): ``high = central + sqrt(sum((high_s - central)^2))``.

When hazards or assets are added together we add like-for-like bands (low +
low, high + high). That assumes outcomes move together (comonotonic), so
portfolio ranges are wider than a full joint simulation would give.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

BANDS = ("low", "central", "high")
ENSEMBLE_PERCENTILES = {"low": 10, "central": 50, "high": 90}
NAMED_PERCENTILES = {"low": "p05", "central": "p50", "high": "p95"}
KEYS = ["asset_id", "hazard", "scenario", "horizon", "metric"]


def summarise(results: pd.DataFrame, metrics: list[str] | tuple[str, ...] = ("eal",)) -> pd.DataFrame:
    """Collapse members to bands.

    Input: one row per ``asset_id, hazard, scenario, horizon, member`` with one
    column per metric. Output: one row per ``asset_id, hazard, scenario,
    horizon, metric`` with columns ``low, central, high``.

    Groups whose members include the named percentiles (p05, p50, p95) use them
    directly; all other groups take the 10th / 50th / 90th percentile across
    members (linear interpolation, as numpy.percentile). Vectorised: one
    group-quantile over the whole table rather than a Python call per group.
    """
    long = results.melt(
        id_vars=["asset_id", "hazard", "scenario", "horizon", "member"],
        value_vars=list(metrics),
        var_name="metric",
    )
    grouped = long.groupby(KEYS, sort=False)["value"]
    quantiles = grouped.quantile([q / 100 for q in ENSEMBLE_PERCENTILES.values()]).unstack()
    quantiles.columns = list(ENSEMBLE_PERCENTILES)
    out = quantiles.reindex(grouped.size().index)  # first-appearance group order

    named = long[long["member"].isin(NAMED_PERCENTILES.values())]
    if not named.empty:
        wide = named.pivot_table(index=KEYS, columns="member", values="value", aggfunc="first")
        complete = wide.dropna(subset=list(NAMED_PERCENTILES.values()))
        for band, name in NAMED_PERCENTILES.items():
            out.loc[complete.index, band] = complete[name].to_numpy()
    return out[list(BANDS)].reset_index()


def add_total(summary: pd.DataFrame, name: str = "total") -> pd.DataFrame:
    """Append a row per asset/scenario/horizon/metric summing all hazards band-wise."""
    keys = [k for k in KEYS if k != "hazard"]
    value_cols = [c for c in summary.columns if c not in KEYS]
    total = summary.groupby(keys, as_index=False, sort=False)[value_cols].sum()
    total["hazard"] = name
    return pd.concat([summary, total[summary.columns]], ignore_index=True)


def combine_sources(central: np.ndarray, sources: list[tuple[np.ndarray, np.ndarray]]) -> tuple[np.ndarray, np.ndarray]:
    """Combine per-source (low, high) values around a shared central estimate.

    For each source we take its largest move below and above the central value
    (a source's "low" setting can occasionally raise the result), then combine
    sources in quadrature.
    """
    central = np.asarray(central, dtype=float)
    down = np.zeros_like(central)
    up = np.zeros_like(central)
    for low, high in sources:
        pair = np.stack([np.asarray(low, dtype=float), np.asarray(high, dtype=float)])
        down += np.square(np.clip(central - pair.min(axis=0), 0, None))
        up += np.square(np.clip(pair.max(axis=0) - central, 0, None))
    return central - np.sqrt(down), central + np.sqrt(up)
