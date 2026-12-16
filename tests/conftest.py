from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from stresstest import PointCache, validate
from stresstest.config import FLOOD_RETURN_PERIODS

N_RP = len(FLOOD_RETURN_PERIODS)


def synthetic_fetcher(calls: list | None = None):
    """Deterministic stand-in for the remote hazard store.

    * Riverine baseline: 1 m at every return period >= 10 years.
    * Riverine future: baseline scaled by a per-GCM factor (0.8 .. 1.6).
    * Coastal: 0 at baseline; 0.5 / 1.0 / 2.0 m for p05 / p50 / p95 at RP >= 100.
    * FLOPROS: no protection (NaN).
    * Latitude 0 is "permanent water" (-9999) for every flood dataset.
    """
    gcm_factor = {"NorESM1-M": 0.8, "GFDL-ESM2M": 1.0, "HadGEM2-ES": 1.2, "IPSL-CM5A-LR": 1.4, "MIROC-ESM-CHEM": 1.6}
    rp = np.array(FLOOD_RETURN_PERIODS)

    heat_gcms = [
        "ACCESS-CM2",
        "CMCC-ESM2",
        "CNRM-CM6-1",
        "MIROC6",
        "MPI-ESM1-2-LR",
        "NorESM2-MM",
        "EC-Earth3",
        "GFDL-ESM4",
        "MRI-ESM2-0",
        "TaiESM1",
    ]

    def heat(dataset: str, n: int) -> np.ndarray:
        # Each model carries its own bias, identical in its historical and future runs,
        # so model-consistent changes are exact: +2 pp work loss and +10% cooling per decade after 2020.
        bias = next(i for i, g in enumerate(heat_gcms) if f"_{g}_" in dataset)
        year = 2020 if "historical" in dataset else int(dataset.rsplit("_", 1)[1])
        decades = (year - 2020) / 10
        if "mean_work_loss" in dataset:
            level = {"low": 0.05, "medium": 0.10, "high": 0.20}[dataset.split("mean_work_loss_")[1].split("_")[0]]
            return np.full((n, 1), level + 0.01 * bias + 0.02 * decades)
        cdd = (1000.0 + 100 * bias) * (1 + 0.1 * decades)
        return np.tile([cdd, cdd / 2, cdd / 3], (n, 1))

    def fetch(dataset: str, lats: np.ndarray, lons: np.ndarray) -> np.ndarray:
        if calls is not None:
            calls.append((dataset, len(lats)))
        n = len(lats)
        lats = np.asarray(lats, dtype=float)
        if dataset.startswith("wind/iris"):
            # Cyclone belt between 10° and 30° latitude: 19 return periods, faster winds by 2050.
            speeds = np.linspace(20, 75, 19) * (1.05 if "2050" in dataset else 1.0)
            out = np.full((n, 19), np.nan)
            out[(np.abs(lats) >= 10) & (np.abs(lats) <= 30)] = speeds
            return out
        if dataset.startswith("chronic_heat/osc/v3/days_tas_above"):
            # Days a year above 25..55 °C; hotter in the future.
            hist = np.array([200, 80, 20, 1, 0, 0, 0], dtype=float)
            future = np.array([240, 130, 50, 10, 1, 0, 0], dtype=float)
            return np.tile(hist if "historical" in dataset else future, (n, 1))
        if dataset.startswith("drought/"):
            # Months a year below SPEI 0, -1, -1.5, -2, -2.5, -3, -3.6; drier in the future.
            hist = np.array([6, 2, 1, 0.3, 0.1, 0, 0])
            future = np.array([7, 3, 2, 1.0, 0.5, 0.2, 0.05])
            return np.tile(hist if "historical" in dataset else future, (n, 1))
        if "jupiter" in dataset:
            return np.full((n, 1), 0.4 if "fire" in dataset else 0.1)
        if dataset.startswith("chronic_heat"):
            return heat(dataset, n)
        if "flopros" in dataset:
            return np.full((n, 2), np.nan)
        profile = np.zeros(N_RP)
        if "inunriver" in dataset:
            factor = 1.0
            for gcm, f in gcm_factor.items():
                if gcm in dataset:
                    factor = f
            profile = np.where(rp >= 10, 1.0 * factor, 0.0)
        elif "inuncoast" in dataset and "historical" not in dataset:
            depth = 0.5 if "perc_05" in dataset else 1.0 if "perc_50" in dataset else 2.0
            profile = np.where(rp >= 100, depth, 0.0)
        out = np.tile(profile, (n, 1))
        out[np.asarray(lats) == 0] = -9999.0
        return out

    return fetch


@pytest.fixture
def cache(tmp_path):
    return PointCache(tmp_path / "cache.parquet", fetcher=synthetic_fetcher())


@pytest.fixture
def portfolio():
    return validate(
        pd.DataFrame(
            {
                "asset_id": ["A", "B", "C"],
                "name": ["Paris office", "Lagos plant", "Offshore"],
                "lat": [48.85, 6.45, 0.0],
                "lon": [2.35, 3.40, -30.0],
                "value": [1_000_000, 2_000_000, 500_000],
                "asset_type": ["commercial", "industrial", "residential"],
            }
        )
    )
