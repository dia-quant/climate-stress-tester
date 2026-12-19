"""Export the stress-test results the static website needs, as compact JSON.

The site (``site/``) shows the included portfolios without a Python server. The slow part, sampling the
hazard data and computing physical losses, runs here; the credit model runs in the browser (a TypeScript
port of ``stresstest.credit``), so its assumptions stay live. This script also writes golden credit outputs
that the site's tests check the port against.

    python scripts/export_site_data.py            # every portfolio in data/portfolios, from the hazard cache

Writes ``site/public/data/`` (served) and ``site/tests/golden/`` (tests only).
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from stresstest import PointCache, load, quality, run
from stresstest.config import DATA_DIR, DEFAULT_CACHE_PATH, FUTURE_YEARS, REFERENCE_DIR, SCENARIOS
from stresstest.credit import (
    DSCR_SCALE,
    LOAN_BOOKS,
    MASTER_SCALE_SOURCE,
    OUTPUT_RESPONSES,
    CreditAssumptions,
    credit_metrics,
    lifetime_credit,
)
from stresstest.hazards.flood import RETURN_PERIODS
from stresstest.protection import PROTECTION_MODES
from stresstest.transition import (
    BASE_YEAR,
    CARBON_MODELS,
    EMISSION_FACTORS,
    MODELS,
    PRICE_UNIT,
    TRANSITION_NAMES,
    age_profile,
    generation_table,
    price_table,
)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "site" / "public" / "data"
GOLDEN = ROOT / "site" / "tests" / "golden"
SIG = 6  # significant digits kept for floats


def _num(x: float) -> float | None:
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return None
    if x == 0:
        return 0
    return float(f"{x:.{SIG}g}")


def frame(df: pd.DataFrame, categorical: tuple[str, ...] = (), exact: bool = False) -> dict:
    """A table as columns. Categorical columns are stored as codes into a list of levels.

    Floats keep ``SIG`` significant digits, or full precision with ``exact`` (small tables the browser's
    credit model reads, where rounding would be magnified).
    """
    out: dict = {"n": len(df), "columns": {}}
    for col in df.columns:
        s = df[col]
        if col in categorical:
            levels = list(dict.fromkeys(s.astype(str)))
            index = {v: i for i, v in enumerate(levels)}
            out["columns"][col] = {"levels": levels, "codes": [index[v] for v in s.astype(str)]}
        elif pd.api.types.is_bool_dtype(s):
            out["columns"][col] = [bool(v) for v in s]
        elif pd.api.types.is_numeric_dtype(s):
            conv = float if exact else _num
            out["columns"][col] = [conv(float(v)) if pd.notna(v) else None for v in s]
        else:
            out["columns"][col] = [None if pd.isna(v) else str(v) for v in s]
    return out


def write(path: Path, obj: object) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, separators=(",", ":"), allow_nan=False)
    path.write_text(text)
    return len(text)


def slug(path: Path) -> str:
    return path.stem


def portfolio_files() -> list[Path]:
    return sorted((DATA_DIR / "portfolios").glob("*.csv"), key=lambda f: -f.stat().st_size)


def coverage_text(pf: pd.DataFrame) -> str:
    countries = pf["country"].fillna(pf["region"]).value_counts()
    where = (
        countries.index[0]
        if len(countries) == 1
        else f"{len(countries)} countries, led by " + ", ".join(countries.index[:3])
    )
    kinds = ", ".join(f"{n} {t}" for t, n in pf["asset_type"].value_counts().items())
    return f"{len(pf)} assets in {where} ({kinds})."


# ------------------------------------------------------------------------------------------------ shared


GLOBE_DOTS = 36000  # Fibonacci lattice points on the globe; site/src/lib/globe regenerates the same lattice


def land_mask(n: int = GLOBE_DOTS) -> str:
    """Which lattice dots fall on land (Natural Earth 1:110m), as little-endian packed bits in base64."""
    import base64

    import shapely

    i = np.arange(n) + 0.5
    lat = np.degrees(np.arcsin(1 - 2 * i / n))
    lon = (np.degrees(np.pi * (1 + 5**0.5) * i) + 180) % 360 - 180
    features = json.loads((REFERENCE_DIR / "countries_110m.geojson").read_text())["features"]
    land = shapely.union_all([shapely.geometry.shape(f["geometry"]) for f in features])
    mask = shapely.contains_xy(land, lon, lat)
    return base64.b64encode(np.packbits(mask, bitorder="little").tobytes()).decode()


def export_meta() -> None:
    method = (ROOT / "docs" / "methodology.md").read_text().split("\n\n", 2)[2]
    limits = (ROOT / "README.md").read_text().split("## Limitations", 1)[1].split("\n## ", 1)[0]
    prices = price_table()[["region", "scenario", "model", "year", "price"]]
    meta = {
        "baseYear": BASE_YEAR,
        "horizons": [str(y) for y in FUTURE_YEARS],
        "returnPeriods": [float(r) for r in RETURN_PERIODS],
        "scenarios": {
            k: {"warming": SCENARIOS[k].warming_2100, "ngfs": SCENARIOS[k].ngfs} for k in ("ssp245", "ssp585")
        },
        "protectionModes": {
            "flopros_min": "FLOPROS Minimum (Conservative)",
            "flopros_max": "FLOPROS Maximum (Optimistic)",
            "none": "No Flood Defences",
        },
        "transitions": TRANSITION_NAMES,
        "carbonModels": CARBON_MODELS,
        "models": list(MODELS),
        "outputResponses": OUTPUT_RESPONSES,
        "loanBooks": LOAN_BOOKS,
        "priceUnit": PRICE_UNIT,
        "masterScale": [
            {"grade": g, "minDscr": None if not math.isfinite(f) else f, "pd": p, "moodys": MASTER_SCALE_SOURCE[g]}
            for g, f, p in DSCR_SCALE
        ],
        "emissionFactors": EMISSION_FACTORS,
        "creditDefaults": dataclasses.asdict(CreditAssumptions()),
        "checks": {k: {"title": t, "description": d} for k, (t, d) in quality.CHECKS.items()},
        "ngfs": {
            "prices": frame(prices, categorical=("region", "scenario", "model"), exact=True),
            "generation": frame(
                generation_table()[["region", "scenario", "model", "fuel", "year", "generation_ej"]],
                categorical=("region", "scenario", "model", "fuel"),
                exact=True,
            ),
            "ageProfile": frame(
                age_profile()[["region", "fuel", "commissioning_year", "capacity_mw"]],
                categorical=("region", "fuel"),
                exact=True,
            ),
        },
        "globe": {"n": GLOBE_DOTS, "land": land_mask()},
        "methodMarkdown": method,
        "limitsMarkdown": "## Limitations" + limits,
    }
    size = write(OUT / "meta.json", meta)
    print(f"meta.json {size / 1e3:.0f} kB")


# ------------------------------------------------------------------------------------------------ per portfolio


def explanations(result, ids: list[str]) -> dict:
    """Plain-English explanation per asset for every scenario and horizon shown in the app."""
    out = {}
    for scenario in ("ssp585", "ssp245"):
        for horizon in [str(y) for y in FUTURE_YEARS]:
            out[f"{scenario}|{horizon}"] = [quality.explain(result, a, scenario, horizon) for a in ids]
    return out


def depth_summary(result) -> dict:
    """Flood depth by return period per asset and hazard: today, and min / median / max across models."""
    rp = [c for c in result.depths.columns if isinstance(c, (int, float)) or str(c).replace(".", "").isdigit()]
    d = result.depths
    rows = []
    for (asset, hazard, scenario, horizon), g in d.groupby(["asset_id", "hazard", "scenario", "horizon"], sort=False):
        vals = np.clip(g[rp].to_numpy(dtype=float), 0, None)
        rows.append(
            {
                "asset_id": asset,
                "hazard": hazard,
                "key": f"{scenario}|{horizon}",
                "lo": [_num(v) for v in vals.min(axis=0)],
                "mid": [_num(v) for v in np.median(vals, axis=0)],
                "hi": [_num(v) for v in vals.max(axis=0)],
            }
        )
    return {"rows": rows}


def design_depths(result) -> list[dict]:
    """Effective defence standard (median across models) per asset, hazard, scenario and horizon."""
    g = result.depths.groupby(["asset_id", "hazard", "scenario", "horizon"], sort=False)
    rows = g.agg(protection_rp=("protection_rp", "median")).reset_index()
    return [
        {"asset_id": r.asset_id, "hazard": r.hazard, "key": f"{r.scenario}|{r.horizon}", "rp": _num(r.protection_rp)}
        for r in rows.itertuples()
    ]


def export_variant(slug_: str, portfolio: pd.DataFrame, protection: str, dynamic: bool) -> dict:
    result = run(portfolio, PointCache(DEFAULT_CACHE_PATH), protection=protection, dynamic_protection=dynamic)
    ids = list(result.portfolio["asset_id"])
    a = result.assets[
        [
            "asset_id",
            "hazard",
            "scenario",
            "horizon",
            "metric",
            "low",
            "central",
            "high",
            "combined_low",
            "combined_high",
        ]
    ]
    t = result.totals.drop(columns=[c for c in result.totals.columns if c.endswith("_pct")])
    q = quality.check_matrix(result)
    variant = {
        "assets": frame(a, categorical=("asset_id", "hazard", "scenario", "horizon", "metric")),
        "totals": frame(t, categorical=("hazard", "scenario", "horizon", "metric")),
        "sources": frame(result.sources, categorical=("scenario", "horizon", "metric", "source")),
        "review": frame(result.review),
        "protection": frame(result.protection, categorical=("asset_id", "hazard", "protection_source")),
        "designDepths": {
            "rows": [
                {
                    "asset_id": r.asset_id,
                    "hazard": r.hazard,
                    "key": f"{r.scenario}|{r.horizon}",
                    "rp": _num(r.protection_rp),
                }
                for r in result.depths.groupby(["asset_id", "hazard", "scenario", "horizon"], sort=False)
                .agg(protection_rp=("protection_rp", "median"))
                .reset_index()
                .itertuples()
            ]
        },
        "quality": frame(q),
        "explain": explanations(result, ids),
        "warnings": result.warnings,
    }
    name = f"{'dyn' if dynamic else 'static'}-{protection}"
    size = write(OUT / slug_ / f"{name}.json", variant)
    print(f"  {slug_}/{name}.json {size / 1e6:.2f} MB")
    return {"result": result, "name": name}


def export_portfolio(path: Path, golden: bool) -> None:
    portfolio = load(path)
    slug_ = slug(path)
    print(slug_)
    variants = []
    first = None
    for protection in PROTECTION_MODES:
        for dynamic in (True, False):
            v = export_variant(slug_, portfolio, protection, dynamic)
            variants.append(v["name"])
            if protection == list(PROTECTION_MODES)[0] and dynamic:
                first = v["result"]
    result = first
    pf = result.portfolio
    base = {
        "name": slug_.replace("_", " ").title(),
        "slug": slug_,
        "currency": str(pf["currency"].iloc[0]),
        "coverage": coverage_text(pf),
        "variants": variants,
        "defaultVariant": variants[0],
        "portfolio": frame(pf),
        "depths": depth_summary(result),
        "chronic": frame(result.chronic, categorical=("asset_id", "hazard", "scenario", "horizon", "metric"))
        if result.chronic is not None
        else None,
        "screening": frame(result.screening, categorical=("asset_id", "screen", "period"))
        if result.screening is not None
        else None,
        "snapped": frame(result.snapped) if result.snapped is not None else None,
        "heat": {
            "totals": frame(result.heat.totals, categorical=("scenario", "horizon", "metric")),
            "assets": frame(result.heat.assets, categorical=("asset_id", "hazard", "scenario", "horizon", "metric")),
        }
        if result.heat is not None
        else None,
    }
    size = write(OUT / slug_ / "base.json", base)
    print(f"  {slug_}/base.json {size / 1e6:.2f} MB")
    if golden:
        export_golden(slug_, result)


# ------------------------------------------------------------------------------------------------ golden tests


GOLDEN_CASES = {
    "default": ({}, "current_policies", "median"),
    "none": ({}, "none", "median"),
    "ndcs_gcam": ({}, "ndcs", "GCAM"),
    "nz_uniform": ({"output_response": "uniform"}, "net_zero_2050", "median"),
    "delayed_fixed": ({"output_response": "fixed"}, "delayed_transition", "MESSAGEix-GLOBIOM"),
    "constant_book": ({"loan_book": "constant"}, "ndcs", "median"),
    "terms": (
        {
            "ltv": 0.5,
            "sizing_dscr": 1.3,
            "loan_tenor_years": 12,
            "interest_rate": 0.11,
            "tariff_per_mwh": 75.0,
            "insured_share": 0.4,
            "asset_life_years": 15,
            "discount_rate": 0.07,
            "carbon_pass_through": 0.5,
            "merchant_pass_through": 0.1,
            "contracted_share": 0.6,
        },
        "below_2c",
        "median",
    ),
}


def export_golden(slug_: str, result) -> None:
    cases = {}
    for name, (overrides, transition, model) in GOLDEN_CASES.items():
        a = CreditAssumptions(**overrides)
        c = credit_metrics(result, a, transition=transition, carbon_model=model)
        loans, _ = lifetime_credit(c, a, transition, model)
        cols = ["asset_id", "scenario", "horizon", "ead", "dscr", "dscr_event", "grade", "pd", "lgd", "el", "ltv"]
        cols += ["transition_cost", "carbon_cost", "utilisation", "retired", "climate_cost", "event_cost", "ngfs_model"]
        cases[name] = {
            "assumptions": overrides,
            "transition": transition,
            "model": model,
            "credit": frame(c[cols].replace([np.inf, -np.inf], np.nan)),
            "lifetime": frame(loans),
        }
    size = write(GOLDEN / f"{slug_}.json", cases)
    print(f"  golden/{slug_}.json {size / 1e6:.2f} MB")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--no-golden", action="store_true", help="skip the golden credit outputs used by the site's tests")
    args = p.parse_args()
    export_meta()
    for path in portfolio_files():
        export_portfolio(path, golden=not args.no_golden)


if __name__ == "__main__":
    main()
