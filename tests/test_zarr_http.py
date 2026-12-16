import json

import numcodecs
import numpy as np
import pytest

from stresstest.zarr_http import ZarrHttpArray

ROOT = "https://example.test/arr"


class FakeResponse:
    def __init__(self, status_code=200, content=b""):
        self.status_code = status_code
        self.content = content

    @property
    def ok(self):
        return self.status_code < 400

    def json(self):
        return json.loads(self.content)

    def raise_for_status(self):
        if not self.ok:
            raise RuntimeError(self.status_code)


class FakeSession:
    """Serves a 2 x 4 x 6 array in 2 x 2 x 3 chunks; chunk (1, 1) is missing."""

    def __init__(self):
        self.data = np.arange(2 * 4 * 6, dtype="<f4").reshape(2, 4, 6)
        codec = numcodecs.Blosc(cname="lz4")
        self.files = {
            ".zarray": json.dumps(
                {
                    "zarr_format": 2,
                    "shape": [2, 4, 6],
                    "chunks": [2, 2, 3],
                    "dtype": "<f4",
                    "compressor": codec.get_config(),
                    "fill_value": -1.0,
                    "order": "C",
                    "filters": None,
                }
            ).encode(),
            # 1-degree pixels, grid spanning lon 0..6, lat 4..0
            ".zattrs": json.dumps(
                {"index_values": [10, 100], "transform_mat3x3": [1, 0, 0, 0, -1, 4, 0, 0, 1]}
            ).encode(),
        }
        for cr in range(2):
            for cc in range(2):
                if (cr, cc) == (1, 1):
                    continue
                block = np.ascontiguousarray(self.data[:, cr * 2 : (cr + 1) * 2, cc * 3 : (cc + 1) * 3])
                self.files[f"0.{cr}.{cc}"] = codec.encode(block)
        self.requests = []

    def get(self, url, timeout=None):
        key = url.removeprefix(ROOT + "/")
        self.requests.append(key)
        return FakeResponse(200, self.files[key]) if key in self.files else FakeResponse(404)


def test_samples_points_and_groups_by_chunk():
    session = FakeSession()
    arr = ZarrHttpArray(ROOT, session=session)
    # (lat, lon) -> (row, col): (3.5, 0.5) -> (0, 0); (3.5, 2.5) -> (0, 2); (2.5, 4.5) -> (1, 4)
    out = arr.sample_points(np.array([3.5, 3.5, 2.5]), np.array([0.5, 2.5, 4.5]))
    np.testing.assert_array_equal(out[0], session.data[:, 0, 0])
    np.testing.assert_array_equal(out[1], session.data[:, 0, 2])
    np.testing.assert_array_equal(out[2], session.data[:, 1, 4])
    assert sorted(k for k in session.requests if k.startswith("0.")) == ["0.0.0", "0.0.1"]
    assert arr.index_values == [10, 100]


def test_missing_chunk_uses_fill_and_outside_is_nan():
    arr = ZarrHttpArray(ROOT, session=FakeSession())
    out = arr.sample_points(np.array([0.5, 10.0]), np.array([5.5, 1.0]))
    np.testing.assert_array_equal(out[0], [-1.0, -1.0])
    assert np.isnan(out[1]).all()


def test_rejects_non_v2():
    session = FakeSession()
    session.files[".zarray"] = json.dumps({"zarr_format": 3}).encode()
    with pytest.raises(ValueError):
        _ = ZarrHttpArray(ROOT, session=session).meta
