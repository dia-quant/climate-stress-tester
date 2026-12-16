"""Build a real-asset portfolio: India's large thermal and nuclear power fleet.

Source: WRI Global Power Plant Database v1.3.0 (CC BY 4.0), which gives plant
names, coordinates, fuel and capacity. We keep Indian coal, gas and nuclear
plants of at least ``--min-mw`` (default 500 MW): the kind of book a lender to
the Indian power sector holds. Thermal plants are sited on rivers and coasts
for cooling water, which makes them a natural test of a flood model.

Asset values are not public, so ``value`` is a *replacement-cost estimate*:
capacity times an overnight capital cost per kW. The defaults below are
round-number assumptions of the right order for India; replace them with your
own. Percentage results within one fuel type do not depend on them, only the
weighting between fuels does.

    python scripts/build_india_power_portfolio.py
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
OUT = Path(__file__).resolve().parents[1] / "data" / "portfolios" / "india_thermal_fleet.csv"

# Assumed overnight capital cost, USD per kW (illustrative; replace with your own).
COST_USD_PER_KW = {"Coal": 1200, "Gas": 700, "Nuclear": 2800}


def build(min_mw: float) -> pd.DataFrame:
    resp = requests.get(GPPD_URL, timeout=120)
    resp.raise_for_status()
    gppd = pd.read_csv(io.StringIO(resp.text), low_memory=False)
    plants = gppd[
        (gppd["country"] == "IND") & gppd["primary_fuel"].isin(COST_USD_PER_KW) & (gppd["capacity_mw"] >= min_mw)
    ].copy()
    plants["value"] = plants["capacity_mw"] * 1000 * plants["primary_fuel"].map(COST_USD_PER_KW)
    out = pd.DataFrame(
        {
            "asset_id": plants["gppd_idnr"],
            "name": plants["name"].str.title(),
            "lat": plants["latitude"].round(4),
            "lon": plants["longitude"].round(4),
            "value": plants["value"].round(0).astype("int64"),
            "asset_type": "industrial",
            "fuel": plants["primary_fuel"],
            "capacity_mw": plants["capacity_mw"],
            "commissioning_year": plants["commissioning_year"].round(0).astype("Int64"),
        }
    )
    return out.sort_values("capacity_mw", ascending=False).reset_index(drop=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--min-mw", type=float, default=500)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()

    df = build(args.min_mw)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.out, index=False)
    by_fuel = df.groupby("fuel").agg(plants=("asset_id", "size"), gw=("capacity_mw", lambda s: s.sum() / 1000))
    print(by_fuel.round(1).to_string())
    gw, bn = df.capacity_mw.sum() / 1000, df.value.sum() / 1e9
    print(f"{len(df)} plants, {gw:,.1f} GW, value USD {bn:,.0f} bn -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
