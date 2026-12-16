"""Pre-fetch hazard values for one or more portfolios into the local point cache.

    python scripts/build_cache.py data/sample_portfolio.csv [more.csv ...]

After this runs, stress tests for these portfolios work offline. New locations
are fetched on demand by the app and CLI, so this is an optimisation, not a
requirement.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from stresstest import PointCache, load  # noqa: E402
from stresstest.config import DEFAULT_CACHE_PATH  # noqa: E402
from stresstest.hazards import flood_members  # noqa: E402
from stresstest.hazards.heat import heat_members  # noqa: E402
from stresstest.protection import FLOPROS_DATASETS  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("portfolios", nargs="+", type=Path)
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE_PATH)
    args = parser.parse_args()

    cache = PointCache(args.cache)
    for path in args.portfolios:
        portfolio = load(path)
        intensities = set(portfolio["work_intensity"].dropna())
        datasets = [m.dataset for m in [*flood_members(), *heat_members(intensities)]]
        datasets += list(FLOPROS_DATASETS.values())
        start = time.time()
        fetched = cache.ensure(
            datasets,
            portfolio["lat"],
            portfolio["lon"],
            progress=lambda done, total: print(f"  {done}/{total} datasets", end="\r", flush=True),
        )
        print(f"{path}: {len(portfolio)} assets, fetched {fetched} datasets in {time.time() - start:.1f}s")
    print(f"Cache: {args.cache} ({len(cache):,} values)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
