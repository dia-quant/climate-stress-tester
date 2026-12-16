"""Load and validate a portfolio of physical assets."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from .damage import ASSET_TYPES
from .hazards.heat import DEFAULT_INTENSITY, WORK_INTENSITIES
from .regions import locate

REQUIRED = ["asset_id", "lat", "lon", "value", "asset_type"]
OPTIONAL_DEFAULTS = {
    "name": None,
    # Height of the ground floor above surrounding ground, in metres. Inundation
    # depth is reduced by this amount before applying the damage curve.
    "elevation_m": 0.0,
    # Share of ``value`` that floods can damage: the structure and contents,
    # not the land. JRC curves are calibrated on construction cost, so where
    # ``value`` is a market value that includes land this should be < 1.
    "structure_share": None,  # blank -> validate(default_structure_share=...)
    # Flood protection standard as a return period in years (e.g. 100). Blank
    # means no protection is assumed, which is conservative.
    "flood_protection_rp": None,
    # Heat: work intensity of the workforce (low / medium / high / none).
    # Blank -> a default by asset type.
    "work_intensity": None,
    # Optional annual costs, so heat impacts can be expressed in money.
    "annual_labour_cost": None,
    "annual_cooling_cost": None,
    # ISO currency code of ``value`` (and of any cost columns); one per portfolio.
    "currency": "USD",
}


class PortfolioError(ValueError):
    pass


def validate(df: pd.DataFrame, default_structure_share: float = 1.0) -> pd.DataFrame:
    """Return a cleaned copy of ``df`` or raise :class:`PortfolioError`.

    ``default_structure_share`` fills blank ``structure_share`` values.
    """
    df = df.copy()
    df.columns = [c.strip().lower() for c in df.columns]
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise PortfolioError(f"Missing required column(s): {', '.join(missing)}")

    for col, default in OPTIONAL_DEFAULTS.items():
        if col not in df.columns:
            df[col] = default

    df["asset_id"] = df["asset_id"].astype(str).str.strip()
    if df["asset_id"].duplicated().any():
        dupes = df.loc[df["asset_id"].duplicated(), "asset_id"].tolist()
        raise PortfolioError(f"Duplicate asset_id values: {dupes[:5]}")
    df["name"] = df["name"].fillna(df["asset_id"])

    numeric = ("lat", "lon", "value", "elevation_m", "flood_protection_rp", "structure_share")
    for col in (*numeric, "annual_labour_cost", "annual_cooling_cost"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["elevation_m"] = df["elevation_m"].fillna(0.0)
    df["structure_share"] = df["structure_share"].fillna(default_structure_share)

    problems = []
    if df[["lat", "lon", "value"]].isna().any().any():
        problems.append("lat, lon and value must all be numeric")
    if not df["lat"].between(-90, 90).all() or not df["lon"].between(-180, 180).all():
        problems.append("lat must be in [-90, 90] and lon in [-180, 180]")
    if (df["value"] < 0).any():
        problems.append("value must be non-negative")
    if not df["structure_share"].between(0, 1, inclusive="right").all():
        problems.append("structure_share must be in (0, 1]")
    df["asset_type"] = df["asset_type"].astype(str).str.strip().str.lower()
    unknown = sorted(set(df["asset_type"]) - set(ASSET_TYPES))
    if unknown:
        problems.append(f"unknown asset_type {unknown}; use one of {sorted(ASSET_TYPES)}")
    intensity = df["work_intensity"].astype("string").str.strip().str.lower()
    intensity = intensity.mask(intensity.isna() | (intensity == ""), df["asset_type"].map(DEFAULT_INTENSITY))
    intensity = intensity.replace("none", pd.NA)
    bad_intensity = sorted(set(intensity.dropna()) - set(WORK_INTENSITIES))
    if bad_intensity:
        problems.append(f"unknown work_intensity {bad_intensity}; use one of {list(WORK_INTENSITIES)} or none")
    df["work_intensity"] = intensity.astype(object).where(intensity.notna(), None)
    df["currency"] = df["currency"].fillna("USD").astype(str).str.strip().str.upper().replace("", "USD")
    if df["currency"].nunique() > 1:
        problems.append(f"one currency per portfolio, found {sorted(df['currency'].unique())}")
    if problems:
        raise PortfolioError("; ".join(problems))

    located = [locate(lat, lon) for lat, lon in zip(df["lat"], df["lon"])]
    df["region"] = [r for r, _ in located]
    df["country"] = [c for _, c in located]
    return df.reset_index(drop=True)


def load(path: str | Path, default_structure_share: float = 1.0) -> pd.DataFrame:
    return validate(pd.read_csv(path), default_structure_share)
