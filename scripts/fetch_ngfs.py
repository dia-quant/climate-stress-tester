"""Download NGFS Phase 5 carbon prices and fossil power generation as tidy reference tables.

Source: NGFS Climate Scenarios, Phase 5 (November 2024), NGFS Scenario Explorer hosted by IIASA, for
the three NGFS process models. Two tables are written to ``data/reference``:

* ``ngfs_phase5_carbon_price.csv``: variable ``Price|Carbon`` (US$2010 per tonne CO2).
* ``ngfs_phase5_generation.csv``: ``Secondary Energy|Electricity|{Coal,Gas,Oil}|w/o CCS`` (EJ a year),
  electricity from unabated fossil plants. The stress tester uses its change from 2025 as the
  utilisation of existing plants, so prices and volumes come from the same model run.

Regions written:

* ``World``: every model's global value.
* ``India``: GCAM and REMIND report India directly; MESSAGEix-GLOBIOM only reports South Asia
  (R12), used as the proxy and recorded in ``source_region``.

Needs network access to the IIASA Scenario Explorer and the ``pyam-iamc`` package:

    pip install pyam-iamc
    python scripts/fetch_ngfs.py
"""

from __future__ import annotations

import pandas as pd
import pyam

from stresstest.config import REFERENCE_DIR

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
PRICE = "Price|Carbon"
GENERATION = {f"Secondary Energy|Electricity|{fuel}|w/o CCS": fuel for fuel in ("Coal", "Gas", "Oil")}
TABLES = {
    "ngfs_phase5_carbon_price.csv": ([PRICE], {"US$2010/t CO2"}, "price_usd2010_per_t"),
    "ngfs_phase5_generation.csv": (list(GENERATION), {"EJ/yr"}, "generation_ej"),
}


def _plain(name: str) -> str:
    """Letters and digits only: the API returns "Below 2°C" with the degree sign mangled."""
    return "".join(ch for ch in name.lower() if ch.isascii() and ch.isalnum())


def tidy(d: pd.DataFrame, value_name: str) -> pd.DataFrame:
    keys = {_plain(k): v for k, v in SCENARIOS.items()}
    names = {_plain(k): k for k in SCENARIOS}
    d = d[d["scenario"].map(_plain).isin(keys)]
    out = pd.DataFrame(
        {
            "scenario": d["scenario"].map(_plain).map(keys),
            "ngfs_scenario": d["scenario"].map(_plain).map(names),
            "model": d["model"].map(MODELS),
            "region": d["region"].map(REGIONS),
            "source_region": d["region"],
            "year": d["year"].astype(int),
        }
    )
    if value_name == "generation_ej":
        out.insert(3, "fuel", d["variable"].map(GENERATION))
    out[value_name] = d["value"].round(6)
    if out.isna().any().any():
        raise ValueError("Unmapped model, scenario, region or variable")
    sort = ["region", "scenario", "model", *(["fuel"] if "fuel" in out else []), "year"]
    return out.sort_values(sort).reset_index(drop=True)


def main() -> None:
    conn = pyam.iiasa.Connection(DATABASE)
    for filename, (variables, units, value_name) in TABLES.items():
        d = conn.query(model=list(MODELS), variable=variables, region=list(REGIONS)).data
        if set(d["unit"]) != units:
            raise ValueError(f"Unexpected units {set(d['unit'])} for {variables}")
        out = tidy(d, value_name)
        path = REFERENCE_DIR / filename
        path.write_text(
            f"# NGFS Climate Scenarios Phase 5 (Nov 2024), NGFS Scenario Explorer (IIASA): {', '.join(variables)}.\n"
            "# Regenerate with scripts/fetch_ngfs.py\n" + out.to_csv(index=False)
        )
        print(f"Wrote {len(out)} rows to {path}")


if __name__ == "__main__":
    main()
