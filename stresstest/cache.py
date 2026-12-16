"""Local point cache for remote hazard values.

Hazard grids are large (global, ~1 km), but a portfolio only needs values at its
asset locations. We store those values in a small long-format Parquet table::

    dataset | lat | lon | idx | value

``dataset`` is the path of the array below the hazard root, ``idx`` is the
position along the array's first dimension (e.g. the return period). Once a
location is cached the stress test runs fully offline.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

from .config import DEFAULT_CACHE_PATH, OSC_HAZARD_ROOT
from .zarr_http import ZarrHttpArray

COORD_DECIMALS = 5  # ~1 m; well below the 1 km hazard grid resolution

# Fetches values for one dataset at many points: (dataset, lats, lons) -> (n, k)
Fetcher = Callable[[str, np.ndarray, np.ndarray], np.ndarray]
ProgressCallback = Callable[[int, int], None]


def remote_fetcher(root: str = OSC_HAZARD_ROOT) -> Fetcher:
    arrays: dict[str, ZarrHttpArray] = {}
    lock = threading.Lock()

    def fetch(dataset: str, lats: np.ndarray, lons: np.ndarray) -> np.ndarray:
        with lock:
            arr = arrays.setdefault(dataset, ZarrHttpArray(f"{root}/{dataset}"))
        return arr.sample_points(lats, lons)

    return fetch


class PointCache:
    """Cached hazard values keyed by (dataset, lat, lon)."""

    COLUMNS = ["dataset", "lat", "lon", "idx", "value"]

    def __init__(self, path: Path | str | None = DEFAULT_CACHE_PATH, fetcher: Fetcher | None = None):
        self.path = Path(path) if path is not None else None
        self.fetcher = fetcher or remote_fetcher()
        self._lock = threading.Lock()
        if self.path is not None and self.path.exists():
            self._df = pd.read_parquet(self.path)
        else:
            self._df = pd.DataFrame(columns=self.COLUMNS).astype(
                {"dataset": str, "lat": float, "lon": float, "idx": int, "value": float}
            )

    @staticmethod
    def _round(values: Iterable[float]) -> np.ndarray:
        return np.round(np.asarray(list(values), dtype=float), COORD_DECIMALS)

    def __len__(self) -> int:
        return len(self._df)

    def _cached_keys(self) -> set[tuple[str, float, float]]:
        keys = self._df[["dataset", "lat", "lon"]].drop_duplicates()
        return set(keys.itertuples(index=False, name=None))

    def ensure(
        self,
        datasets: Iterable[str],
        lats: Iterable[float],
        lons: Iterable[float],
        max_workers: int = 8,
        progress: ProgressCallback | None = None,
    ) -> int:
        """Fetch and store any (dataset, point) pairs not yet in the cache.

        Returns the number of datasets that needed fetching.
        """
        points = list(dict.fromkeys(zip(self._round(lats), self._round(lons))))
        cached = self._cached_keys()
        todo: dict[str, list[tuple[float, float]]] = {}
        for ds in dict.fromkeys(datasets):
            missing = [p for p in points if (ds, p[0], p[1]) not in cached]
            if missing:
                todo[ds] = missing
        if not todo:
            return 0

        frames: list[pd.DataFrame] = []
        done = 0
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futures = {
                pool.submit(self.fetcher, ds, np.array([p[0] for p in pts]), np.array([p[1] for p in pts])): (ds, pts)
                for ds, pts in todo.items()
            }
            for fut in as_completed(futures):
                ds, pts = futures[fut]
                values = np.atleast_2d(fut.result())
                n_points, n_idx = values.shape
                frames.append(
                    pd.DataFrame(
                        {
                            "dataset": ds,
                            "lat": np.repeat([p[0] for p in pts], n_idx),
                            "lon": np.repeat([p[1] for p in pts], n_idx),
                            "idx": np.tile(np.arange(n_idx), n_points),
                            "value": values.ravel(),
                        }
                    )
                )
                done += 1
                if progress:
                    progress(done, len(todo))

        with self._lock:
            self._df = pd.concat([self._df, *frames], ignore_index=True)
            self.save()
        return len(todo)

    def lookup(self, datasets: Iterable[str], lats: Iterable[float], lons: Iterable[float]) -> pd.DataFrame:
        """Return cached rows for the given datasets and points (long format)."""
        lats_r, lons_r = self._round(lats), self._round(lons)
        wanted = pd.DataFrame({"lat": lats_r, "lon": lons_r}).drop_duplicates()
        df = self._df[self._df["dataset"].isin(list(datasets))]
        return df.merge(wanted, on=["lat", "lon"], how="inner")

    def save(self) -> None:
        if self.path is None:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._df.to_parquet(self.path, index=False)
