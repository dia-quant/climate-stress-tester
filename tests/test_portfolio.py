from pathlib import Path

import pandas as pd
import pytest

from stresstest import PortfolioError, validate
from stresstest.portfolio import load


def _df(**overrides):
    base = {"asset_id": ["A"], "lat": [48.85], "lon": [2.35], "value": [1.0], "asset_type": ["Commercial "]}
    base.update(overrides)
    return pd.DataFrame(base)


def test_defaults_and_normalisation():
    df = validate(_df())
    row = df.iloc[0]
    assert row.asset_type == "commercial"
    assert row["name"] == "A"
    assert row.elevation_m == 0.0
    assert pd.isna(row.flood_protection_rp)
    assert (row.region, row.country) == ("Europe", "France")


@pytest.mark.parametrize(
    "lat, lon, region",
    [
        (19.43, -99.13, "Central & South America"),  # Mexico City
        (-23.55, -46.63, "Central & South America"),  # Sao Paulo
        (40.71, -74.0, "North America"),  # New York (coastal snap)
        (6.45, 3.40, "Africa"),  # Lagos
        (35.68, 139.69, "Asia"),  # Tokyo
        (-33.87, 151.21, "Oceania"),  # Sydney
        (0.0, -30.0, "Global"),  # mid-Atlantic
    ],
)
def test_region_assignment(lat, lon, region):
    assert validate(_df(lat=[lat], lon=[lon])).iloc[0].region == region


@pytest.mark.parametrize(
    "overrides, message",
    [
        ({"asset_type": ["castle"]}, "unknown asset_type"),
        ({"lat": [95.0]}, "lat must be"),
        ({"value": ["lots"]}, "numeric"),
        ({"value": [-5]}, "non-negative"),
        (
            {"asset_id": ["A", "A"], "lat": [1, 2], "lon": [1, 2], "value": [1, 1], "asset_type": ["industrial"] * 2},
            "Duplicate",
        ),
    ],
)
def test_rejects_bad_rows(overrides, message):
    with pytest.raises(PortfolioError, match=message):
        validate(_df(**overrides))


def test_missing_columns():
    with pytest.raises(PortfolioError, match="value"):
        validate(_df().drop(columns="value"))


def test_sample_portfolio_is_valid():
    df = load(Path(__file__).parent / "fixtures" / "sample_portfolio.csv")
    assert len(df) >= 10
    assert set(df.region) <= {"Europe", "North America", "Central & South America", "Asia", "Africa", "Oceania"}


def test_structure_share_default_and_validation():
    assert validate(_df()).iloc[0].structure_share == 1.0
    assert validate(_df(), default_structure_share=0.6).iloc[0].structure_share == 0.6
    assert validate(_df(structure_share=[0.3]), default_structure_share=0.6).iloc[0].structure_share == 0.3
    with pytest.raises(PortfolioError, match="structure_share"):
        validate(_df(structure_share=[1.5]))
