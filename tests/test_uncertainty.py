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
