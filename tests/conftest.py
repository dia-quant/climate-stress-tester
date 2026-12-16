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

    def fetch(dataset: str, lats: np.ndarray, lons: np.ndarray) -> np.ndarray:
        if calls is not None:
            calls.append((dataset, len(lats)))
        n = len(lats)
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
