import numpy as np

from conftest import synthetic_fetcher
from stresstest import PointCache


def test_fetches_once_then_serves_from_disk(tmp_path):
    calls = []
    path = tmp_path / "c.parquet"
    cache = PointCache(path, fetcher=synthetic_fetcher(calls))
    ds = ["inundation/wri/v2/inunriver_historical_000000000WATCH_1980"]
    assert cache.ensure(ds, [10.0, 20.0], [1.0, 2.0]) == 1
    assert cache.ensure(ds, [10.0, 20.0], [1.0, 2.0]) == 0
    assert len(calls) == 1

    reopened = PointCache(path, fetcher=synthetic_fetcher(calls))
    assert reopened.ensure(ds, [10.0], [1.0]) == 0
    rows = reopened.lookup(ds, [10.0], [1.0])
    assert len(rows) == 9 and rows["value"].max() == 1.0


def test_only_missing_points_are_fetched(tmp_path):
    calls = []
    cache = PointCache(tmp_path / "c.parquet", fetcher=synthetic_fetcher(calls))
    ds = ["x/inunriver_a"]
    cache.ensure(ds, [1.0], [1.0])
    cache.ensure(ds, [1.0, 2.0], [1.0, 2.0])
    assert calls == [("x/inunriver_a", 1), ("x/inunriver_a", 1)]


def test_coordinates_are_rounded(tmp_path):
    calls = []
    cache = PointCache(None, fetcher=synthetic_fetcher(calls))
    cache.ensure(["d"], [1.0000001], [2.0])
    cache.ensure(["d"], [1.0], [2.0000004])
    assert len(calls) == 1
    np.testing.assert_allclose(cache.lookup(["d"], [1.0], [2.0])["lat"].unique(), [1.0])
