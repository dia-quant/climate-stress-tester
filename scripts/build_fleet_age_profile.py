"""Build the fossil fleet age profile used to retire plants oldest first.

For India and the world, and for coal, gas and oil, the installed capacity by commissioning year from
the WRI Global Power Plant Database v1.3.0 (plants with a recorded year). The stress tester places each
plant in its fleet by commissioning year: when NGFS says a fleet's output falls by a given share, that
share of the fleet's capacity closes, oldest first.

    python scripts/build_fleet_age_profile.py            # downloads GPPD
    python scripts/build_fleet_age_profile.py gppd.csv   # or uses a local copy
"""

from __future__ import annotations

import sys

import pandas as pd
from build_power_portfolio import load_gppd

from stresstest.config import REFERENCE_DIR

OUT = REFERENCE_DIR / "fleet_age_profile.csv"
FUELS = ("Coal", "Gas", "Oil")
# Region name as used for NGFS figures (stresstest.transition.price_region) -> GPPD country codes; None = all.
REGIONS = {"India": ["IND"], "World": None}


def build(gppd: pd.DataFrame) -> pd.DataFrame:
    plants = gppd[gppd["primary_fuel"].isin(FUELS) & gppd["commissioning_year"].notna()]
    frames = []
    for region, countries in REGIONS.items():
        sel = plants if countries is None else plants[plants["country"].isin(countries)]
        g = (
            sel.assign(year=sel["commissioning_year"].astype(float).astype(int))
            .groupby(["primary_fuel", "year"])["capacity_mw"]
            .sum()
            .reset_index()
        )
        g.insert(0, "region", region)
        frames.append(g)
    out = pd.concat(frames, ignore_index=True).rename(columns={"primary_fuel": "fuel", "year": "commissioning_year"})
    out["capacity_mw"] = out["capacity_mw"].round(1)
    return out.sort_values(["region", "fuel", "commissioning_year"]).reset_index(drop=True)


def main() -> None:
    gppd = pd.read_csv(sys.argv[1], low_memory=False) if len(sys.argv) > 1 else load_gppd()
    out = build(gppd)
    OUT.write_text(
        "# Installed capacity (MW) by commissioning year, WRI Global Power Plant Database v1.3.0 (CC BY 4.0),\n"
        "# plants with a recorded year. Regenerate with scripts/build_fleet_age_profile.py\n" + out.to_csv(index=False)
    )
    print(f"Wrote {len(out)} rows to {OUT}")


if __name__ == "__main__":
    main()
