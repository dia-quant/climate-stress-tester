import pandas as pd
import pytest

from stresstest.uncertainty import add_total, summarise


def _rows(hazard, members, values):
    return [
        {"asset_id": "A", "hazard": hazard, "scenario": "ssp585", "horizon": "2050", "member": m, "eal": v}
        for m, v in zip(members, values)
    ]


def test_gcm_members_use_percentiles():
    df = pd.DataFrame(_rows("riverine_flood", list("abcde"), [1, 2, 3, 4, 5]))
    row = summarise(df).iloc[0]
    assert (row.low, row.central, row.high) == pytest.approx((1.4, 3.0, 4.6))


def test_named_percentile_members_are_used_directly():
    df = pd.DataFrame(_rows("coastal_flood", ["p05", "p50", "p95"], [10, 20, 40]))
    row = summarise(df).iloc[0]
    assert (row.low, row.central, row.high) == (10, 20, 40)


def test_single_member_collapses_to_point():
    df = pd.DataFrame(_rows("riverine_flood", ["WATCH"], [7.0]))
    row = summarise(df).iloc[0]
    assert row.low == row.central == row.high == 7.0


def test_total_adds_bands():
    df = pd.DataFrame(
        _rows("riverine_flood", list("abcde"), [1, 2, 3, 4, 5])
        + _rows("coastal_flood", ["p05", "p50", "p95"], [10, 20, 40])
    )
    out = add_total(summarise(df))
    total = out[out.hazard == "total"].iloc[0]
    assert (total.low, total.central, total.high) == pytest.approx((11.4, 23.0, 44.6))


def test_combine_sources_in_quadrature():
    import numpy as np

    from stresstest.uncertainty import combine_sources

    low, high = combine_sources(
        np.array([10.0]), [(np.array([7.0]), np.array([14.0])), (np.array([6.0]), np.array([13.0]))]
    )
    assert low[0] == pytest.approx(10 - 5.0)  # sqrt(3^2 + 4^2)
    assert high[0] == pytest.approx(10 + 5.0)  # sqrt(4^2 + 3^2)
    # A source whose both settings fall below the central value only widens the low side
    low, high = combine_sources(np.array([10.0]), [(np.array([8.0]), np.array([9.0]))])
    assert (low[0], high[0]) == (8.0, 10.0)
