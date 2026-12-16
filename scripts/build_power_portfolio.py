"""Build real-asset portfolios of power plants from the WRI Global Power Plant Database.

Source: WRI Global Power Plant Database v1.3.0 (CC BY 4.0): plant names,
coordinates, fuel and capacity. Each portfolio is a filter on that database
(see ``PRESETS``); add a preset to add a portfolio. The dashboard offers every
CSV in ``data/portfolios``, so no app change is needed.

Thermal and nuclear plants sit on rivers and coasts for cooling water, which
makes them a natural test of a flood model. Hydro dams are left out: they sit
in river channels, where a flood-depth model is not meaningful.

Asset values are not public, so ``value`` is a *replacement-cost estimate*:
capacity times an overnight capital cost per kW. The defaults are round-number
assumptions of the right order; replace them with your own. Percentage results
within one fuel type do not depend on them, only the weighting between fuels.

    python scripts/build_power_portfolio.py            # all presets
    python scripts/build_power_portfolio.py india_thermal_power_fleet
"""

from __future__ import annotations

import argparse
import io
from pathlib import Path

import pandas as pd
import requests

GPPD_URL = (
    "https://raw.githubusercontent.com/wri/global-power-plant-database/master/"
    "output_database/global_power_plant_database.csv"
)
OUT_DIR = Path(__file__).resolve().parents[1] / "data" / "portfolios"

# Assumed overnight capital cost, USD per kW (illustrative; replace with your own).
COST_USD_PER_KW = {"Coal": 1200, "Gas": 700, "Oil": 1000, "Nuclear": 2800}

PRESETS = {
    "india_thermal_power_fleet": {
        "countries": ["IND"],
        "fuels": ["Coal", "Gas", "Nuclear"],
        "min_mw": 500,
    },
    "global_large_power_plants": {
        "exclude_countries": ["IND"],  # India has its own portfolio
        "fuels": ["Coal", "Gas", "Oil", "Nuclear"],
        "min_mw": 2500,
    },
}


def load_gppd() -> pd.DataFrame:
    resp = requests.get(GPPD_URL, timeout=120)
    resp.raise_for_status()
    return pd.read_csv(io.StringIO(resp.text), low_memory=False)


def build(gppd: pd.DataFrame, countries=None, exclude_countries=None, fuels=None, min_mw: float = 0) -> pd.DataFrame:
    plants = gppd[gppd["primary_fuel"].isin(fuels or list(COST_USD_PER_KW)) & (gppd["capacity_mw"] >= min_mw)]
    if countries:
        plants = plants[plants["country"].isin(countries)]
    if exclude_countries:
        plants = plants[~plants["country"].isin(exclude_countries)]
    plants = plants.copy()
    plants["value"] = plants["capacity_mw"] * 1000 * plants["primary_fuel"].map(COST_USD_PER_KW)
    out = pd.DataFrame(
        {
            "asset_id": plants["gppd_idnr"],
            "name": plants["name"].str.title(),
            "lat": plants["latitude"].round(4),
            "lon": plants["longitude"].round(4),
            "value": plants["value"].round(0).astype("int64"),
            "currency": "USD",
            "asset_type": "industrial",
            "fuel": plants["primary_fuel"],
            "capacity_mw": plants["capacity_mw"],
            "country_code": plants["country"],
            "commissioning_year": plants["commissioning_year"].round(0).astype("Int64"),
        }
    )
    return out.sort_values("capacity_mw", ascending=False).reset_index(drop=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("presets", nargs="*", choices=[[], *PRESETS], help="Presets to build (default: all)")
    args = parser.parse_args()

    gppd = load_gppd()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name in args.presets or list(PRESETS):
        df = build(gppd, **PRESETS[name])
        path = OUT_DIR / f"{name}.csv"
        df.to_csv(path, index=False)
        gw, bn = df.capacity_mw.sum() / 1000, df.value.sum() / 1e9
        n = df.country_code.nunique()
        where = f"{n} country" if n == 1 else f"{n} countries"
        print(f"{name}: {len(df)} plants in {where}, {gw:,.0f} GW, USD {bn:,.0f} bn")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
