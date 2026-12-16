"""Download NGFS Phase 5 carbon price paths and write them as a tidy reference table.

Source: NGFS Climate Scenarios, Phase 5 (November 2024), NGFS Scenario Explorer hosted by IIASA,
variable ``Price|Carbon`` (US$2010 per tonne CO2), for the three NGFS process models.

Regions written:

* ``World``: every model's global price.
* ``India``: GCAM and REMIND report India directly; MESSAGEix-GLOBIOM only reports South Asia
  (R12), used as the proxy and recorded in ``source_region``.

Needs network access to the IIASA Scenario Explorer and the ``pyam-iamc`` package:

    pip install pyam-iamc
    python scripts/fetch_ngfs_carbon_prices.py
"""

from __future__ import annotations

import pandas as pd
import pyam

from stresstest.config import REPO_ROOT

OUT = REPO_ROOT / "data" / "reference" / "ngfs_phase5_carbon_price.csv"
DATABASE = "ngfs_phase_5"
MODELS = {
    "GCAM 6.0 NGFS": "GCAM",
    "MESSAGEix-GLOBIOM 2.0-M-R12-NGFS": "MESSAGEix-GLOBIOM",
    "REMIND-MAgPIE 3.3-4.8": "REMIND-MAgPIE",
}
# Source region -> region used here.
REGIONS = {
    "World": "World",
    "GCAM 6.0 NGFS|India": "India",
    "REMIND-MAgPIE 3.3-4.8|India": "India",
    "MESSAGEix-GLOBIOM 2.0-R12|South Asia": "India",
}
SCENARIOS = {
    "Current Policies": "current_policies",
    "Nationally Determined Contributions (NDCs)": "ndcs",
    "Fragmented World": "fragmented_world",
    "Delayed transition": "delayed_transition",
    "Below 2°C": "below_2c",
    "Low demand": "low_demand",
    "Net Zero 2050": "net_zero_2050",
}


def _plain(name: str) -> str:
    """Letters and digits only: the API returns "Below 2°C" with the degree sign mangled."""
    return "".join(ch for ch in name.lower() if ch.isascii() and ch.isalnum())


def main() -> None:
    conn = pyam.iiasa.Connection(DATABASE)
    d = conn.query(model=list(MODELS), variable="Price|Carbon", region=list(REGIONS)).data
    keys = {_plain(k): v for k, v in SCENARIOS.items()}
    d = d[d["scenario"].map(_plain).isin(keys)]
    units = set(d["unit"])
    if units != {"US$2010/t CO2"}:
        raise ValueError(f"Unexpected units {units}")
    out = pd.DataFrame(
        {
            "scenario": d["scenario"].map(_plain).map(keys),
            "ngfs_scenario": d["scenario"].map(_plain).map({_plain(k): k for k in SCENARIOS}),
            "model": d["model"].map(MODELS),
            "region": d["region"].map(REGIONS),
            "source_region": d["region"],
            "year": d["year"].astype(int),
            "price_usd2010_per_t": d["value"].round(3),
        }
    )
    out = out.sort_values(["region", "scenario", "model", "year"]).reset_index(drop=True)
    if out.isna().any().any():
        raise ValueError("Unmapped model, scenario or region")
    OUT.write_text(
        "# NGFS Climate Scenarios Phase 5 (Nov 2024), NGFS Scenario Explorer (IIASA), variable Price|Carbon.\n"
        "# Regenerate with scripts/fetch_ngfs_carbon_prices.py\n" + out.to_csv(index=False)
    )
    print(f"Wrote {len(out)} rows to {OUT}")


if __name__ == "__main__":
    main()
