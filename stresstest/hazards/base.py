"""Shared types for hazard sources."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import pandas as pd

from ..cache import PointCache, ProgressCallback


@dataclass(frozen=True)
class HazardMember:
    """One hazard dataset for one scenario, horizon and ensemble member.

    ``member`` identifies a single realisation used for the uncertainty range:
    a climate model (riverine flood) or a sea-level-rise percentile (coastal).
    """

    hazard: str
    scenario: str
    horizon: str  # "baseline" or a year such as "2050"
    member: str
    dataset: str  # path below the hazard root


def sample_members(
    cache: PointCache,
    members: Sequence[HazardMember],
    portfolio: pd.DataFrame,
    progress: ProgressCallback | None = None,
) -> pd.DataFrame:
    """Sample every member at every asset.

    Returns a long table with columns
    ``asset_id, hazard, scenario, horizon, member, idx, value``.
    """
    datasets = [m.dataset for m in members]
    cache.ensure(datasets, portfolio["lat"], portfolio["lon"], progress=progress)
    values = cache.lookup(datasets, portfolio["lat"], portfolio["lon"])

    assets = portfolio[["asset_id", "lat", "lon"]].copy()
    assets["lat"] = PointCache._round(assets["lat"])
    assets["lon"] = PointCache._round(assets["lon"])
    meta = pd.DataFrame([m.__dict__ for m in members])

    out = assets.merge(values, on=["lat", "lon"]).merge(meta, on="dataset")
    return out[["asset_id", "hazard", "scenario", "horizon", "member", "idx", "value"]]
