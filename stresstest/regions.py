"""Assign assets to the continental regions used by the JRC damage curves.

Uses the Natural Earth 1:110m country boundaries (public domain). At that scale
coastlines are generalised, so coastal assets often fall just outside every
polygon; we then use the nearest country within ``MAX_SNAP_DEG``.
"""

from __future__ import annotations

import json
from functools import lru_cache

import numpy as np
from shapely import STRtree
from shapely.geometry import Point, shape

from .config import REFERENCE_DIR

GLOBAL = "Global"
JRC_REGIONS = ("Europe", "North America", "Central & South America", "Asia", "Africa", "Oceania")
MAX_SNAP_DEG = 2.0


def _jrc_region(continent: str, subregion: str) -> str:
    if subregion in ("Central America", "Caribbean") or continent == "South America":
        return "Central & South America"
    if continent in JRC_REGIONS:
        return continent
    return GLOBAL


@lru_cache(maxsize=1)
def _index() -> tuple[STRtree, list, list[str], list[str]]:
    with open(REFERENCE_DIR / "countries_110m.geojson") as fh:
        features = json.load(fh)["features"]
    geoms = [shape(f["geometry"]) for f in features]
    regions = [_jrc_region(f["properties"]["CONTINENT"], f["properties"]["SUBREGION"]) for f in features]
    countries = [f["properties"]["NAME"] for f in features]
    return STRtree(geoms), geoms, regions, countries


def locate(lat: float, lon: float) -> tuple[str, str | None]:
    """Return ``(jrc_region, country_name)`` for a point."""
    tree, geoms, regions, countries = _index()
    pt = Point(lon, lat)
    hits = tree.query(pt, predicate="intersects")
    if len(hits) == 0:
        nearest = tree.nearest(pt)
        if nearest is None or geoms[nearest].distance(pt) > MAX_SNAP_DEG:
            return GLOBAL, None
        hits = np.array([nearest])
    i = int(hits[0])
    return regions[i], countries[i]
