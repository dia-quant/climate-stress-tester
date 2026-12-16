"""Scenario, horizon and dataset configuration shared across the package."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parent
REPO_ROOT = PACKAGE_ROOT.parent
DATA_DIR = REPO_ROOT / "data"
REFERENCE_DIR = DATA_DIR / "reference"
DEFAULT_CACHE_PATH = DATA_DIR / "cache" / "hazard_points.parquet"

# Public, anonymous-read mirror of WRI Aqueduct Floods (and other indicators)
# maintained by the OS-Climate project.
OSC_BUCKET_URL = "https://os-climate-physical-risk.s3.amazonaws.com"
OSC_HAZARD_ROOT = f"{OSC_BUCKET_URL}/hazard-indicators/hazard.zarr"

# Return periods (years) on the Aqueduct flood grids, in array order.
FLOOD_RETURN_PERIODS: tuple[float, ...] = (2, 5, 10, 25, 50, 100, 250, 500, 1000)


@dataclass(frozen=True)
class Scenario:
    """A climate scenario as exposed to users.

    Aqueduct Floods v2 is driven by CMIP5 RCPs. We present them alongside the
    closest CMIP6 SSP pathway so results line up with the heat and water layers
    added later, but the underlying data is RCP-based.
    """

    id: str
    label: str
    rcp: str | None  # Aqueduct naming, e.g. "rcp4p5"; None for the baseline


BASELINE = Scenario("baseline", "Baseline (historical)", None)
SCENARIOS: dict[str, Scenario] = {
    s.id: s
    for s in (
        BASELINE,
        Scenario("ssp245", "SSP2-4.5 / RCP4.5 (middle of the road)", "rcp4p5"),
        Scenario("ssp585", "SSP5-8.5 / RCP8.5 (high emissions)", "rcp8p5"),
    )
}

FUTURE_YEARS: tuple[int, ...] = (2030, 2050, 2080)

# Five CMIP5 GCMs used for Aqueduct riverine projections, as they appear in the
# dataset names (zero-padded to a fixed width by WRI).
RIVERINE_GCMS: tuple[str, ...] = (
    "00000NorESM1-M",
    "0000GFDL-ESM2M",
    "0000HadGEM2-ES",
    "00IPSL-CM5A-LR",
    "MIROC-ESM-CHEM",
)

# Coastal projections are given at three sea-level-rise percentiles. Aqueduct's
# un-suffixed dataset is the 95th percentile.
COASTAL_SLR_PERCENTILES: dict[str, str] = {"p05": "_perc_05", "p50": "_perc_50", "p95": ""}
