"""Run the stress test: hazard sampling -> damage -> expected annual loss."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .cache import PointCache, ProgressCallback
from .config import FUTURE_YEARS
from .damage import get_curve
from .eal import expected_annual_loss
from .hazards import flood_members, sample_members
from .hazards.flood import FLOOD_HAZARDS, RETURN_PERIODS
from .protection import ProtectionMode, protection_table
from .uncertainty import BANDS, add_total, summarise

MEMBER_KEYS = ["asset_id", "hazard", "scenario", "horizon", "member"]
NODATA_THRESHOLD = -9000.0  # WRI uses -9999 for permanent water / outside the model domain


@dataclass
class StressTestResult:
    portfolio: pd.DataFrame
    protection: pd.DataFrame  # protection standard per asset and flood type
    depths: pd.DataFrame  # one row per member, one column per return period (metres)
    members: pd.DataFrame  # EAL per member
    assets: pd.DataFrame  # low/central/high EAL per asset, hazard, scenario, horizon
    totals: pd.DataFrame  # portfolio-wide bands per hazard, scenario, horizon
    warnings: list[str]


def _portfolio_protection(portfolio: pd.DataFrame) -> pd.DataFrame:
    """Protection taken only from the portfolio's own column."""
    return pd.DataFrame(
        [(a, h, p) for a, p in zip(portfolio["asset_id"], portfolio["flood_protection_rp"]) for h in FLOOD_HAZARDS],
        columns=["asset_id", "hazard", "protection_rp"],
    )


def flood_eal(depths: pd.DataFrame, portfolio: pd.DataFrame, protection: pd.DataFrame | None = None) -> pd.DataFrame:
    """Expected annual loss for each row of a depth table.

    ``depths`` has the member keys plus one column per return period (metres).
    Asset attributes (type, region, value, elevation) come from ``portfolio``;
    protection standards per asset and flood type from ``protection`` (default:
    the portfolio's ``flood_protection_rp`` column).
    """
    if protection is None:
        protection = _portfolio_protection(portfolio)
    rp = np.array(RETURN_PERIODS, dtype=float)
    df = depths.merge(
        portfolio[["asset_id", "asset_type", "region", "value", "elevation_m"]], on="asset_id", how="left"
    ).merge(protection[["asset_id", "hazard", "protection_rp"]], on=["asset_id", "hazard"], how="left")

    raw = df[list(RETURN_PERIODS)].to_numpy(dtype=float)
    raw = np.where(np.isnan(raw) | (raw < 0), 0.0, raw)  # nodata -> dry (reported by run())
    effective = np.clip(raw - df["elevation_m"].to_numpy(dtype=float)[:, None], 0.0, None)

    frac = np.zeros_like(effective)
    for (asset_type, region), idx in df.groupby(["asset_type", "region"]).indices.items():
        frac[idx] = get_curve(asset_type, region)(effective[idx])
    value = df["value"].to_numpy(dtype=float)
    losses = frac * value[:, None]

    eal = np.empty(len(df))
    prot = df["protection_rp"].to_numpy(dtype=float)
    unprotected = np.isnan(prot)
    eal[unprotected] = expected_annual_loss(rp, losses[unprotected])
    for level in np.unique(prot[~unprotected]):
        sel = prot == level
        eal[sel] = expected_annual_loss(rp, losses[sel], protection_rp=float(level))

    out = df[MEMBER_KEYS].copy()
    out["eal"] = eal
    out["eal_pct"] = np.divide(eal, value, out=np.zeros_like(eal), where=value > 0) * 100
    return out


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


def run(
    portfolio: pd.DataFrame,
    cache: PointCache,
    scenarios: list[str] | None = None,
    years: tuple[int, ...] = FUTURE_YEARS,
    protection: ProtectionMode = "flopros_min",
    progress: ProgressCallback | None = None,
) -> StressTestResult:
    """Run the flood stress test for a validated portfolio."""
    members = flood_members(scenarios, years)
    samples = sample_members(cache, members, portfolio, progress=progress)
    prot = protection_table(cache, portfolio, protection)

    depths = samples.pivot_table(index=MEMBER_KEYS, columns="idx", values="value", aggfunc="first")
    depths.columns = [RETURN_PERIODS[int(i)] for i in depths.columns]
    depths = depths.reset_index()

    member_eal = flood_eal(depths, portfolio, prot)
    per_asset = add_total(summarise(member_eal), name="flood_total")

    values = portfolio.set_index("asset_id")["value"]
    asset_values = per_asset["asset_id"].map(values)
    for band in BANDS:
        per_asset[f"{band}_pct"] = per_asset[band] / asset_values * 100

    totals = per_asset.groupby(["hazard", "scenario", "horizon"], as_index=False, sort=False)[list(BANDS)].sum()
    totals[[f"{b}_pct" for b in BANDS]] = totals[list(BANDS)] / values.sum() * 100

    return StressTestResult(portfolio, prot, depths, member_eal, per_asset, totals, nodata_warnings(depths, portfolio))
