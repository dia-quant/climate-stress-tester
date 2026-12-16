"""Run the stress test: hazard sampling -> damage -> loss metrics -> uncertainty.

Metrics per asset, hazard, scenario and horizon:

* ``eal``: expected annual loss.
* ``loss_rp100`` / ``loss_rp250``: loss from the 1-in-100 and 1-in-250 year
  flood (zero where defences hold). Portfolio values for these are the *sum*
  of asset event losses, i.e. an upper bound that assumes every asset is hit
  by its own 1-in-100 year flood in the same year. A true portfolio
  probable-maximum-loss needs a spatially correlated event set, which the
  open data does not provide.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .cache import PointCache, ProgressCallback
from .config import FUTURE_YEARS
from .damage import CurveVariant, get_curve
from .eal import event_loss, expected_annual_loss
from .hazards import flood_members, sample_members
from .hazards.flood import FLOOD_HAZARDS, RETURN_PERIODS
from .heat import HeatResult, run_heat
from .protection import ProtectionMode, effective_protection, protection_table
from .uncertainty import BANDS, KEYS, add_total, combine_sources, summarise

MEMBER_KEYS = ["asset_id", "hazard", "scenario", "horizon", "member"]
METRICS = ("eal", "loss_rp100", "loss_rp250")
METRIC_LABELS = {
    "eal": "Expected annual loss",
    "loss_rp100": "1-in-100 year event loss",
    "loss_rp250": "1-in-250 year event loss",
}
TOTAL = "flood_total"
NODATA_THRESHOLD = -9000.0  # WRI uses -9999 for permanent water / outside the model domain

# Review thresholds: results beyond these are reported but flagged for a human.
CHRONIC_DEPTH_M = 0.10  # water at the 2-year event, above floor level, with no defence against it
REVIEW_EAL_PCT = 5.0  # expected annual loss above this % of value in any scenario

# Sensitivity settings: (column prefix, curve variant, protection mode or None for the central mode)
SOURCE_COLUMNS = {
    "climate": ("low", "high"),
    "vulnerability": ("vuln_low", "vuln_high"),
    "protection": ("prot_low", "prot_high"),
}


@dataclass
class StressTestResult:
    portfolio: pd.DataFrame
    protection: pd.DataFrame  # design protection standard per asset and flood type
    depths: pd.DataFrame  # one row per member: depths per return period + effective protection
    members: pd.DataFrame  # metrics per ensemble member (central assumptions)
    assets: pd.DataFrame  # bands per asset, hazard, scenario, horizon, metric
    totals: pd.DataFrame  # portfolio sums of the asset table, with combined range recomputed
    sources: pd.DataFrame  # portfolio uncertainty broken down by source
    review: pd.DataFrame  # assets flagged for manual review, with reasons
    warnings: list[str]
    heat: HeatResult | None = None  # work hours lost and cooling demand


def _portfolio_protection(portfolio: pd.DataFrame) -> pd.DataFrame:
    """Protection taken only from the portfolio's own column."""
    return pd.DataFrame(
        [(a, h, p) for a, p in zip(portfolio["asset_id"], portfolio["flood_protection_rp"]) for h in FLOOD_HAZARDS],
        columns=["asset_id", "hazard", "protection_rp"],
    )


def flood_metrics(
    depths: pd.DataFrame,
    portfolio: pd.DataFrame,
    protection: pd.DataFrame | None = None,
    curve_variant: CurveVariant = "mean",
    dynamic_protection: bool = True,
) -> pd.DataFrame:
    """Loss metrics for each row of a depth table.

    ``depths`` has the member keys plus one column per return period (metres).
    Asset attributes come from ``portfolio``; design protection standards per
    asset and flood type from ``protection`` (default: the portfolio's
    ``flood_protection_rp`` column).
    """
    if protection is None:
        protection = _portfolio_protection(portfolio)
    rp = np.array(RETURN_PERIODS, dtype=float)
    attrs = portfolio.set_index("asset_id")
    df = depths[MEMBER_KEYS].join(
        attrs[["asset_type", "region", "value", "elevation_m", "structure_share"]], on="asset_id"
    )

    raw = depths[list(RETURN_PERIODS)].to_numpy(dtype=float)
    raw = np.where(np.isnan(raw) | (raw < 0), 0.0, raw)  # nodata -> dry (reported by run())
    effective = np.clip(raw - df["elevation_m"].to_numpy(dtype=float)[:, None], 0.0, None)

    frac = np.zeros_like(effective)
    for (asset_type, region), idx in df.groupby(["asset_type", "region"]).indices.items():
        frac[idx] = get_curve(asset_type, region, curve_variant)(effective[idx])
    value = df["value"].to_numpy(dtype=float)
    damageable = value * df["structure_share"].to_numpy(dtype=float)
    losses = frac * damageable[:, None]

    prot = effective_protection(depths, protection, RETURN_PERIODS, dynamic=dynamic_protection)
    eal = np.empty(len(df))
    unprotected = np.isnan(prot)
    eal[unprotected] = expected_annual_loss(rp, losses[unprotected])
    for level in np.unique(prot[~unprotected]):
        sel = prot == level
        eal[sel] = expected_annual_loss(rp, losses[sel], protection_rp=float(level))

    out = df[MEMBER_KEYS].copy()
    out["protection_rp"] = prot
    out["eal"] = eal
    out["loss_rp100"] = event_loss(rp, losses, 100, prot)
    out["loss_rp250"] = event_loss(rp, losses, 250, prot)
    return out


def _central_only(members: pd.DataFrame) -> pd.Series:
    """Central band of every asset/hazard/metric, including the flood total."""
    return add_total(summarise(members, METRICS), name=TOTAL).set_index(KEYS)["central"]


def nodata_warnings(depths: pd.DataFrame, portfolio: pd.DataFrame) -> list[str]:
    """Flag assets whose location has no flood data (water or out of domain)."""
    rp_cols = list(RETURN_PERIODS)
    nodata = depths[rp_cols].isna().all(axis=1) | (depths[rp_cols] < NODATA_THRESHOLD).any(axis=1)
    flagged = depths.loc[nodata, ["asset_id", "hazard"]].drop_duplicates()
    names = portfolio.set_index("asset_id")["name"]
    return [
        f"{names.get(a, a)} ({a}): no {h.replace('_', ' ')} data at this location "
        "(permanent water or outside the model domain); treated as dry. Check the coordinates."
        for a, h in flagged.itertuples(index=False)
    ]


def review_flags(
    depths: pd.DataFrame, members: pd.DataFrame, assets: pd.DataFrame, portfolio: pd.DataFrame
) -> pd.DataFrame:
    """Assets whose results should not be used without a human look.

    * Chronic flooding: water above floor level in the baseline 2-year flood
      with no defence against it. Either the point is mislocated (e.g. in a
      river channel) or the site is already flooded most years; in both cases
      an annual-loss figure is not meaningful.
    * Implausibly high EAL: above REVIEW_EAL_PCT of value per year in any
      scenario. A standing asset rarely loses that much every year.
    """
    elevation = portfolio.set_index("asset_id")["elevation_m"]
    base = depths[depths["scenario"] == "baseline"].merge(members[MEMBER_KEYS + ["protection_rp"]], on=MEMBER_KEYS)
    depth_rp2 = np.nan_to_num(base[RETURN_PERIODS[0]].to_numpy(dtype=float), nan=0.0)
    above_floor = depth_rp2 - base["asset_id"].map(elevation).to_numpy(dtype=float)
    undefended = ~(base["protection_rp"].to_numpy(dtype=float) > RETURN_PERIODS[0])
    chronic = base[(above_floor > CHRONIC_DEPTH_M) & undefended]

    rows = [
        (a, f"chronic {h.replace('_', ' ')}: {d:.2f} m in the baseline 2-year flood with no defence")
        for a, h, d in zip(chronic["asset_id"], chronic["hazard"], chronic[RETURN_PERIODS[0]])
    ]
    eal = assets[(assets["hazard"] == TOTAL) & (assets["metric"] == "eal")]
    worst = eal.groupby("asset_id")["central_pct"].max()
    rows += [
        (a, f"expected annual loss up to {pct:.1f}% of value per year (threshold {REVIEW_EAL_PCT:g}%)")
        for a, pct in worst[worst > REVIEW_EAL_PCT].items()
    ]
    review = pd.DataFrame(rows, columns=["asset_id", "reason"])
    review["name"] = review["asset_id"].map(portfolio.set_index("asset_id")["name"])
    return review[["asset_id", "name", "reason"]]


def run(
    portfolio: pd.DataFrame,
    cache: PointCache,
    scenarios: list[str] | None = None,
    years: tuple[int, ...] = FUTURE_YEARS,
    protection: ProtectionMode = "flopros_min",
    dynamic_protection: bool = True,
    include_heat: bool = True,
    progress: ProgressCallback | None = None,
) -> StressTestResult:
    """Run the flood stress test for a validated portfolio.

    The earliest horizon (2030) is always computed: riverine defences are
    anchored to it (see ``protection.PROTECTION_ANCHOR``).
    """
    years = tuple(sorted({*years, min(FUTURE_YEARS)}))
    members = flood_members(scenarios, years)
    samples = sample_members(cache, members, portfolio, progress=progress)
    depths = samples.pivot_table(index=MEMBER_KEYS, columns="idx", values="value", aggfunc="first")
    depths.columns = [RETURN_PERIODS[int(i)] for i in depths.columns]
    depths = depths.reset_index()

    prot = protection_table(cache, portfolio, protection)

    def metrics(prot_table: pd.DataFrame, variant: CurveVariant = "mean") -> pd.DataFrame:
        return flood_metrics(depths, portfolio, prot_table, variant, dynamic_protection)

    # Central assumptions, climate band from the ensemble.
    member_metrics = metrics(prot)
    assets = add_total(summarise(member_metrics, METRICS), name=TOTAL)

    # One-at-a-time sensitivities for the other sources.
    idx = assets.set_index(KEYS).index
    assets["vuln_low"] = _central_only(metrics(prot, "low")).reindex(idx).to_numpy()
    assets["vuln_high"] = _central_only(metrics(prot, "high")).reindex(idx).to_numpy()
    if protection == "none":
        # No defences is already the worst case; the band runs down to the FLOPROS maximum.
        prot_low, prot_high = protection_table(cache, portfolio, "flopros_max"), prot
    else:
        prot_low = protection_table(cache, portfolio, "flopros_max")
        prot_high = protection_table(cache, portfolio, "flopros_min")
    assets["prot_low"] = _central_only(metrics(prot_low)).reindex(idx).to_numpy()
    assets["prot_high"] = _central_only(metrics(prot_high)).reindex(idx).to_numpy()
    _add_combined(assets)

    values = portfolio.set_index("asset_id")["value"]
    _add_pct(assets, assets["asset_id"].map(values))

    review = review_flags(depths, member_metrics, assets, portfolio)
    value_cols = [c for c in assets.columns if c not in KEYS and not c.endswith("_pct")]
    totals = assets.groupby(["hazard", "scenario", "horizon", "metric"], as_index=False, sort=False)[value_cols].sum()
    _add_combined(totals)  # recombine at portfolio level rather than summing asset quadratures
    flagged = assets[assets["asset_id"].isin(review["asset_id"])]
    flagged_central = flagged.groupby(["hazard", "scenario", "horizon", "metric"])["central"].sum()
    totals["central_under_review"] = (
        totals.set_index(["hazard", "scenario", "horizon", "metric"]).index.map(flagged_central).fillna(0.0).to_numpy()
    )
    _add_pct(totals, values.sum())

    depths = depths.merge(member_metrics[MEMBER_KEYS + ["protection_rp"]], on=MEMBER_KEYS)
    heat = run_heat(portfolio, cache, scenarios, years, progress=progress) if include_heat else None
    return StressTestResult(
        portfolio,
        prot,
        depths,
        member_metrics,
        assets,
        totals,
        _source_table(totals),
        review,
        nodata_warnings(depths, portfolio),
        heat,
    )


def _add_combined(df: pd.DataFrame) -> None:
    sources = [(df[lo], df[hi]) for lo, hi in SOURCE_COLUMNS.values()]
    low, high = combine_sources(df["central"].to_numpy(), [(a.to_numpy(), b.to_numpy()) for a, b in sources])
    df["combined_low"] = np.clip(low, 0, None)
    df["combined_high"] = high


def _add_pct(df: pd.DataFrame, denominator) -> None:
    for col in [*BANDS, "combined_low", "combined_high"]:
        df[f"{col}_pct"] = df[col] / denominator * 100


def _source_table(totals: pd.DataFrame) -> pd.DataFrame:
    """Portfolio uncertainty by source for the flood total."""
    t = totals[totals["hazard"] == TOTAL]
    frames = []
    for source, (lo, hi) in {**SOURCE_COLUMNS, "combined": ("combined_low", "combined_high")}.items():
        f = t[["scenario", "horizon", "metric", "central"]].copy()
        f["source"] = source
        f["low"] = np.minimum(t[lo], t[hi]).to_numpy()
        f["high"] = np.maximum(t[lo], t[hi]).to_numpy()
        frames.append(f)
    out = pd.concat(frames, ignore_index=True)
    out["width"] = out["high"] - out["low"]
    return out[["scenario", "horizon", "metric", "source", "low", "central", "high", "width"]]
