"""Minimal read-only access to Zarr v2 arrays served over plain HTTP(S).

The hazard indicators we use are 3-D Zarr arrays shaped
``(index, rows, cols)`` -- e.g. ``(return_period, lat, lon)`` -- on a regular
lat/lon grid whose affine transform is stored in ``.zattrs``.

We only ever need values at a handful of points, so instead of pulling in a
full Zarr/fsspec/s3fs stack we fetch exactly the chunks that contain those
points, decode them with ``numcodecs`` and pick out the pixels. Points that fall
in the same chunk share a single download.
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass
from functools import cached_property

import numcodecs
import numpy as np
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


def _make_session() -> requests.Session:
    session = requests.Session()
    retry = Retry(total=4, backoff_factor=0.5, status_forcelist=(429, 500, 502, 503, 504))
    session.mount("https://", HTTPAdapter(max_retries=retry, pool_maxsize=16))
    session.mount("http://", HTTPAdapter(max_retries=retry, pool_maxsize=16))
    return session


_SESSION = _make_session()


@dataclass(frozen=True)
class GridTransform:
    """Affine transform from pixel (col, row) to (lon, lat)."""

    a: float  # pixel width (degrees)
    b: float
    c: float  # lon of the left edge
    d: float
    e: float  # pixel height (negative for north-up grids)
    f: float  # lat of the top edge

    @classmethod
    def from_mat3x3(cls, mat: list[float]) -> GridTransform:
        a, b, c, d, e, f = mat[:6]
        if b != 0 or d != 0:
            raise ValueError("Rotated grids are not supported")
        return cls(a, b, c, d, e, f)

    def to_pixel(self, lat: float, lon: float) -> tuple[int, int]:
        col = math.floor((lon - self.c) / self.a)
        row = math.floor((lat - self.f) / self.e)
        return row, col


class ZarrHttpArray:
    """A lazily-opened remote Zarr v2 array."""

    def __init__(self, url: str, session: requests.Session | None = None, timeout: float = 60):
        self.url = url.rstrip("/")
        self.session = session or _SESSION
        self.timeout = timeout

    def _get(self, key: str) -> requests.Response:
        return self.session.get(f"{self.url}/{key}", timeout=self.timeout)

    @cached_property
    def meta(self) -> dict:
        resp = self._get(".zarray")
        resp.raise_for_status()
        meta = resp.json()
        if meta.get("zarr_format") != 2:
            raise ValueError(f"Only Zarr v2 is supported: {self.url}")
        if meta.get("order", "C") != "C" or meta.get("filters"):
            raise ValueError(f"Unsupported array layout: {self.url}")
        return meta

    @cached_property
    def attrs(self) -> dict:
        resp = self._get(".zattrs")
        return resp.json() if resp.ok else {}

    @property
    def shape(self) -> tuple[int, ...]:
        return tuple(self.meta["shape"])

    @property
    def chunks(self) -> tuple[int, ...]:
        return tuple(self.meta["chunks"])

    @cached_property
    def transform(self) -> GridTransform:
        return GridTransform.from_mat3x3(self.attrs["transform_mat3x3"])

    @property
    def index_values(self) -> list[float]:
        return list(self.attrs.get("index_values", range(self.shape[0])))

    def _decode_chunk(self, payload: bytes) -> np.ndarray:
        compressor = self.meta.get("compressor")
        raw = numcodecs.get_codec(compressor).decode(payload) if compressor else payload
        return np.frombuffer(raw, dtype=np.dtype(self.meta["dtype"])).reshape(self.chunks)

    def _fill(self) -> float:
        fill = self.meta.get("fill_value")
        return np.nan if fill is None else float(fill)

    def sample_points(self, lats: np.ndarray, lons: np.ndarray) -> np.ndarray:
        """Return values for each point, shape ``(n_points, n_index)``.

        Points outside the grid get NaN. Chunks missing on the server are
        treated as the array's fill value, as Zarr does.
        """
        lats = np.asarray(lats, dtype=float)
        lons = np.asarray(lons, dtype=float)
        n_index, n_rows, n_cols = self.shape
        c_index, c_rows, c_cols = self.chunks
        if c_index != n_index:
            raise ValueError("Arrays chunked along the index dimension are not supported")

        out = np.full((len(lats), n_index), np.nan, dtype=float)
        by_chunk: dict[tuple[int, int], list[tuple[int, int, int]]] = defaultdict(list)
        for i, (lat, lon) in enumerate(zip(lats, lons)):
            row, col = self.transform.to_pixel(lat, lon)
            if 0 <= row < n_rows and 0 <= col < n_cols:
                by_chunk[(row // c_rows, col // c_cols)].append((i, row % c_rows, col % c_cols))

        for (chunk_row, chunk_col), members in by_chunk.items():
            resp = self._get(f"0.{chunk_row}.{chunk_col}")
            if resp.status_code in (403, 404):
                # Missing chunk: every value is the fill value.
                for i, _, _ in members:
                    out[i, :] = self._fill()
                continue
            resp.raise_for_status()
            chunk = self._decode_chunk(resp.content)
            for i, r, c in members:
                out[i, :] = chunk[:, r, c]
        return out
