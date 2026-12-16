"""Heat metrics: work hours lost and cooling demand, optionally in money.

Per asset, scenario and horizon (low / central / high across climate models):

* ``work_loss_pct``: share of working hours lost to heat stress, at the
  asset's work intensity (``work_intensity`` column, or a default by asset type).
* ``work_loss_change_pp``: change from the same model's historical run, in
  percentage points. This is the climate-driven part; today's level is
  already in the asset's operating costs.
* ``cdd``: cooling degree days above 18 °C.
* ``cdd_change_pct``: change in cooling degree days from the same model's
  historical run.
* ``labour_cost_increase``: ``work_loss_change`` × ``annual_labour_cost``,
  where that column is given.
* ``cooling_cost_increase``: ``cdd_change`` × ``annual_cooling_cost``, where
  given (cooling energy assumed proportional to degree days).

Money metrics are only produced for assets that supply the cost column: heat
has no natural link to asset value the way flood damage does.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .cache import PointCache, ProgressCallback
from .config import FUTURE_YEARS
from .hazards import sample_members
from .hazards.heat import COOLING, COOLING_THRESHOLD_INDEX, WORK_LOSS, heat_members
from .uncertainty import BANDS, summarise

MEMBER_KEYS = ["asset_id", "hazard", "scenario", "horizon", "member"]
PCT_METRICS = ("work_loss_pct", "work_loss_change_pp", "cdd", "cdd_change_pct")
MONEY_METRICS = ("labour_cost_increase", "cooling_cost_increase")
HEAT_METRIC_LABELS = {
    "work_loss_pct": "Work hours lost (%)",
    "work_loss_change_pp": "Change in work hours lost (pp)",
    "cdd": "Cooling degree days (°C·day)",
    "cdd_change_pct": "Change in cooling degree days (%)",
    "labour_cost_increase": "Labour cost increase (per year)",
    "cooling_cost_increase": "Cooling cost increase (per year)",
}


@dataclass
class HeatResult:
    members: pd.DataFrame  # metrics per climate model
    assets: pd.DataFrame  # low/central/high per asset, scenario, horizon, metric
    totals: pd.DataFrame  # portfolio: money summed, indicators value-weighted


def _with_baseline(df: pd.DataFrame, value_col: str) -> pd.DataFrame:
    """Attach each model's own historical value to every row."""
    base = df[df["scenario"] == "baseline"][["asset_id", "member", value_col]]
    return df.merge(base.rename(columns={value_col: "historical"}), on=["asset_id", "member"], how="left")


def heat_metrics(samples: pd.DataFrame, portfolio: pd.DataFrame) -> pd.DataFrame:
    """Member-level heat metrics from sampled indicator values."""
    attrs = portfolio.set_index("asset_id")
    frames = []

    wl = samples[samples["hazard"].str.startswith(WORK_LOSS)].copy()
    if len(wl):
        # Keep only the intensity that applies to each asset.
        wl["intensity"] = wl["hazard"].str.removeprefix(f"{WORK_LOSS}_")
        wl = wl[wl["intensity"] == wl["asset_id"].map(attrs["work_intensity"])]
        wl = wl[MEMBER_KEYS + ["value"]].assign(hazard=WORK_LOSS)
        wl["work_loss_pct"] = wl["value"].clip(lower=0) * 100
        wl = _with_baseline(wl, "work_loss_pct")
        wl["work_loss_change_pp"] = np.where(
            wl["scenario"] == "baseline", np.nan, wl["work_loss_pct"] - wl["historical"]
        )
        cost = wl["asset_id"].map(attrs["annual_labour_cost"]).to_numpy(dtype=float)
        wl["labour_cost_increase"] = wl["work_loss_change_pp"] / 100 * cost
        frames.append(wl.drop(columns=["value", "historical"]))

    cdd = samples[(samples["hazard"] == COOLING) & (samples["idx"] == COOLING_THRESHOLD_INDEX)].copy()
    if len(cdd):
        cdd = cdd[MEMBER_KEYS + ["value"]].rename(columns={"value": "cdd"})
        cdd = _with_baseline(cdd, "cdd")
        ratio = np.divide(cdd["cdd"], cdd["historical"], out=np.full(len(cdd), np.nan), where=cdd["historical"] > 0)
        cdd["cdd_change_pct"] = np.where(cdd["scenario"] == "baseline", np.nan, (ratio - 1) * 100)
        cost = cdd["asset_id"].map(attrs["annual_cooling_cost"]).to_numpy(dtype=float)
        cdd["cooling_cost_increase"] = cdd["cdd_change_pct"] / 100 * cost
        frames.append(cdd.drop(columns=["historical"]))

    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=MEMBER_KEYS)


def _summarise_heat(members: pd.DataFrame) -> pd.DataFrame:
    parts = []
    for hazard, metrics in (
        (WORK_LOSS, ["work_loss_pct", "work_loss_change_pp", "labour_cost_increase"]),
        (COOLING, ["cdd", "cdd_change_pct", "cooling_cost_increase"]),
    ):
        sub = members[members["hazard"] == hazard]
        if len(sub):
            out = summarise(sub, metrics)
            parts.append(out.dropna(subset=["central"]))
    if not parts:
        return pd.DataFrame(columns=["asset_id", "hazard", "scenario", "horizon", "metric", *BANDS])
    return pd.concat(parts, ignore_index=True)


def _totals(assets: pd.DataFrame, portfolio: pd.DataFrame) -> pd.DataFrame:
    """Money metrics are summed; indicators are averaged, weighted by asset value."""
    values = portfolio.set_index("asset_id")["value"]
    rows = []
    for (scenario, horizon, metric), g in assets.groupby(["scenario", "horizon", "metric"], sort=False):
        if metric in MONEY_METRICS:
            agg = {b: g[b].sum() for b in BANDS}
        else:
            w = g["asset_id"].map(values).to_numpy(dtype=float)
            agg = {b: float(np.average(g[b], weights=w)) if w.sum() > 0 else np.nan for b in BANDS}
        rows.append({"scenario": scenario, "horizon": horizon, "metric": metric, "assets": len(g), **agg})
    totals = pd.DataFrame(rows)
    if totals.empty:
        return totals
    # A value-weighted mean of % changes lets cool sites with tiny baselines dominate.
    # Express the portfolio change as weighted degree days relative to the weighted baseline.
    cdd = totals[totals["metric"] == "cdd"].set_index(["scenario", "horizon"])
    if ("baseline", "baseline") in cdd.index:
        base = cdd.loc[("baseline", "baseline"), "central"]
        is_change = totals["metric"] == "cdd_change_pct"
        for i in totals.index[is_change]:
            key = (totals.at[i, "scenario"], totals.at[i, "horizon"])
            if key in cdd.index and base > 0:
                for b in BANDS:
                    totals.at[i, b] = (cdd.loc[key, b] / base - 1) * 100
    return totals


def run_heat(
    portfolio: pd.DataFrame,
    cache: PointCache,
    scenarios: list[str] | None = None,
    years: tuple[int, ...] = FUTURE_YEARS,
    progress: ProgressCallback | None = None,
) -> HeatResult:
    intensities = {i for i in portfolio["work_intensity"].dropna().unique()}
    members = heat_members(intensities, scenarios, years)
    samples = sample_members(cache, members, portfolio, progress=progress)
    metrics = heat_metrics(samples, portfolio)
    assets = _summarise_heat(metrics)
    return HeatResult(metrics, assets, _totals(assets, portfolio))
