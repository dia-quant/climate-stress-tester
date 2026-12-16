"""Command-line entry point: ``python -m stresstest PORTFOLIO.csv``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

from . import PointCache, load, run
from .config import DEFAULT_CACHE_PATH, FUTURE_YEARS, SCENARIOS
from .protection import PROTECTION_MODES


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="stresstest", description="Flood stress test for a portfolio of assets.")
    parser.add_argument("portfolio", type=Path, help="CSV with asset_id, lat, lon, value, asset_type")
    parser.add_argument(
        "--scenario",
        action="append",
        choices=[s for s in SCENARIOS if s != "baseline"],
        help="Scenario(s) to run (default: all)",
    )
    parser.add_argument("--year", action="append", type=int, choices=FUTURE_YEARS, help="Horizon(s) (default: all)")
    parser.add_argument(
        "--protection",
        choices=list(PROTECTION_MODES),
        default="flopros_min",
        help="Default flood protection where the portfolio gives none (default: flopros_min)",
    )
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE_PATH, help="Hazard point cache (Parquet)")
    parser.add_argument("--out", type=Path, help="Write per-asset results to this CSV")
    args = parser.parse_args(argv)

    portfolio = load(args.portfolio)
    cache = PointCache(args.cache)

    def progress(done: int, total: int) -> None:
        if done == total or done % 10 == 0:
            print(f"Fetched hazard data: {done}/{total} datasets", file=sys.stderr, flush=True)

    result = run(
        portfolio, cache, args.scenario, tuple(args.year or FUTURE_YEARS), protection=args.protection, progress=progress
    )

    for w in result.warnings:
        print(f"WARNING: {w}", file=sys.stderr)

    totals = result.totals[result.totals["hazard"] == "flood_total"]
    pd.set_option("display.width", 120)
    print(f"\nPortfolio: {len(portfolio)} assets, total value {portfolio['value'].sum():,.0f}\n")
    print("Portfolio flood expected annual loss (EAL)")
    print(
        totals[["scenario", "horizon", "low", "central", "high", "central_pct"]]
        .rename(columns={"central_pct": "central_%_of_value"})
        .to_string(index=False, float_format=lambda v: f"{v:,.2f}")
    )

    if args.out:
        result.assets.merge(portfolio[["asset_id", "name", "region", "country"]], on="asset_id").to_csv(
            args.out, index=False
        )
        print(f"\nPer-asset results written to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
