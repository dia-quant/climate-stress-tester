import numpy as np
import pytest

from stresstest.damage import get_curve


def test_dry_assets_take_no_damage():
    # The North American residential curve is 0.20 at 0 m (basements); dry must still be 0.
    curve = get_curve("residential", "North America")
    assert curve(0.0) == 0.0
    assert curve(-1.0) == 0.0
    assert curve(0.01) > 0.19


def test_known_jrc_values_and_clamping():
    curve = get_curve("residential", "Europe")
    np.testing.assert_allclose(curve([0.5, 1.0, 6.0, 12.0]), [0.25, 0.40, 1.0, 1.0])
    assert curve(0.75) == pytest.approx(0.325)  # linear interpolation


def test_monotonic():
    for asset_type in ("residential", "commercial", "industrial"):
        frac = get_curve(asset_type, "Asia")(np.linspace(0, 8, 50))
        assert np.all(np.diff(frac) >= 0)


def test_falls_back_to_global_curve():
    curve = get_curve("commercial", "Africa")  # no African commercial curve in JRC
    assert curve.source_region == "Global"


def test_falls_back_to_mean_when_no_global_curve():
    curve = get_curve("residential", "Global")  # JRC gives no global residential mean
    assert curve.source_region == "mean of regions"
    assert 0 < curve(1.0) < 1


def test_unknown_asset_type():
    with pytest.raises(ValueError):
        get_curve("spaceport", "Europe")
