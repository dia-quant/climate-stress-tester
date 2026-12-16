"""Pre-fetch every hazard value a portfolio needs into the local point cache.

    python scripts/build_cache.py data/portfolios/*.csv

Runs the full pipeline once per portfolio (floods, wind, heat, drought,
screening), so the cache always covers every hazard the app uses. After this,
the app and CLI run these portfolios offline.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from stresstest import PointCache, load, run  # noqa: E402
from stresstest.config import DEFAULT_CACHE_PATH  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("portfolios", nargs="+", type=Path)
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE_PATH)
    args = parser.parse_args()

    cache = PointCache(args.cache)
    for path in args.portfolios:
        start = time.time()
        portfolio = load(path)
        run(portfolio, cache)
        print(f"{path}: {len(portfolio)} assets ready in {time.time() - start:.1f}s")
    print(f"Cache: {args.cache} ({len(cache):,} values)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
