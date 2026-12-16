# Climate Portfolio Stress Tester

Estimate how physical climate hazards translate into **expected annual loss (EAL)** for a
global portfolio of real assets, today and under future climate scenarios, with an
uncertainty range from the spread across climate models.

> **Status:** milestone 1 of 3. The flood engine (riverine + coastal) and the CLI work end to end.
> A Streamlit dashboard plus heat and water-stress hazards are next. See [Roadmap](#roadmap).

```
$ stresstest data/sample_portfolio.csv

Portfolio: 16 assets, total value 1,660,000,000

Portfolio flood expected annual loss (EAL)
scenario  horizon           low       central          high  central_%_of_value
baseline baseline 39,861,657.96 39,861,657.96 39,861,657.96                2.40
  ssp245     2050 38,429,635.10 46,517,903.61 52,027,511.23                2.80
  ssp585     2050 41,692,702.23 50,638,518.44 58,208,749.02                3.05
  ssp585     2080 53,155,382.20 59,638,894.89 65,749,779.48                3.59
  ...
```

The largest movers in the (fictional) sample portfolio are delta cities, where sea-level rise
and subsidence compound: Ho Chi Minh City goes from 9% to 33% of asset value per year by 2080
under SSP5-8.5, and Dhaka from 4% to 18%.

## Quick start

```bash
pip install -e ".[dev]"
stresstest data/sample_portfolio.csv --out results.csv   # or: python -m stresstest ...
pytest
```

Options:

| Flag | Meaning |
|---|---|
| `--scenario ssp245 --scenario ssp585` | Scenarios to run (default: both) |
| `--year 2050` | Horizons: 2030, 2050, 2080 (default: all) |
| `--protection flopros_min\|flopros_max\|none` | Default flood defences where the portfolio gives none |
| `--out results.csv` | Per-asset low / central / high EAL for every hazard, scenario and horizon |

The sample portfolio's hazard values ship in `data/cache/`, so it runs offline. For a new
portfolio, values are fetched on first use (about 15 s for 16 assets) and cached. To prefetch:
`python scripts/build_cache.py my_portfolio.csv`.

### Portfolio format

| Column | Required | Description |
|---|---|---|
| `asset_id` | yes | Unique identifier |
| `lat`, `lon` | yes | WGS84 decimal degrees |
| `value` | yes | Replacement value (any currency; results are in the same unit) |
| `asset_type` | yes | `residential`, `commercial`, `industrial`, `transport`, `infrastructure`, `agriculture` |
| `name` | no | Display name |
| `elevation_m` | no | Ground floor height above surrounding ground (m); subtracted from flood depth |
| `flood_protection_rp` | no | Flood defence standard as a return period (years); overrides FLOPROS |

## Method

```
asset (lat, lon) ──► hazard: flood depth at 9 return periods (2 to 1000 y), per scenario / horizon / model
                 ──► damage: JRC depth-damage curve for the asset type and continent → loss at each return period
                 ──► EAL: integrate loss over annual exceedance probability, net of flood defences
                 ──► uncertainty: low / central / high across climate models or sea-level percentiles
```

1. **Hazard.** WRI Aqueduct Floods v2 gives inundation depth on a global ~1 km grid for return
   periods from 2 to 1000 years. Riverine projections come from 5 CMIP5 climate models and coastal
   projections from 3 sea-level-rise percentiles (5th, 50th, 95th), including land subsidence.
2. **Vulnerability.** JRC global depth-damage functions (Huizinga et al., 2017) give the damaged
   fraction of value at each depth, by continent and asset class. Where a continent has no curve
   for a class we fall back to the global curve. Each asset's continent comes from Natural Earth
   boundaries.
3. **Adaptation.** `elevation_m` reduces the effective depth. Flood defences remove all events
   more frequent than the protection standard. By default the standard is the FLOPROS minimum
   estimate for the location; `flood_protection_rp` overrides it.
4. **EAL.** We apply the trapezoidal rule over exceedance probability, with a flat tail beyond the
   1000-year event and no loss from events more frequent than 2 years
   ([`stresstest/eal.py`](stresstest/eal.py)).
5. **Uncertainty.** Riverine flood uses the 10th, 50th and 90th percentiles across the 5 climate
   models. Coastal flood uses the 5th, 50th and 95th sea-level-rise percentiles directly. Hazards
   and assets are summed band by band (low with low, high with high), which assumes they move
   together. That makes the range wider than a full joint simulation would, which is the safer
   error for screening.

### Scenarios

| Here | Flood data actually used |
|---|---|
| `baseline` | Historical: riverine WATCH 1960–1999 (centred 1980); coastal present day |
| `ssp245` | RCP4.5 |
| `ssp585` | RCP8.5 |

Aqueduct Floods predates CMIP6, so the flood layers are RCP-based. The labels pair each RCP with
its nearest SSP so they line up with the CMIP6 heat and water layers planned next.

## Limitations (read before quoting numbers)

This is a **screening tool**, not an engineering or underwriting model.

- **Resolution.** Hazard grids are ~1 km and assets are points. A 1 km cell can contain both a
  riverbank and a hilltop, so asset-level results are indicative. Portfolio totals are more robust.
- **Flood defences.** FLOPROS is coarse and often out of date. Supply `flood_protection_rp` where
  you know better: it is the single biggest lever on the result.
- **Baseline vs. models.** The riverine baseline comes from observed climate (WATCH), while
  projections come from climate models. A near-term projection can therefore sit below the
  baseline, as several 2030 results do.
- **Damage only.** Results cover direct physical damage to the asset. Business interruption,
  supply chains, insurance and the value of the land are out of scope.
- **Sample portfolio.** The assets are fictional. Some coordinates were placed on flood-exposed
  pixels near each city to illustrate the method.

## Project layout

```
stresstest/
  config.py          scenarios, horizons, dataset naming
  zarr_http.py       reads points from remote Zarr v2 arrays (only the chunks needed)
  cache.py           local Parquet cache of hazard values at asset locations
  hazards/flood.py   Aqueduct riverine and coastal datasets per scenario, horizon and member
  protection.py      FLOPROS default flood protection standards
  damage.py          JRC depth-damage curves
  regions.py         asset → continent (Natural Earth)
  eal.py             expected annual loss integration
  uncertainty.py     ensemble → low / central / high
  engine.py          runs the pipeline
  __main__.py        CLI
scripts/build_cache.py  prefetch hazard values for portfolios
data/                   sample portfolio, reference data, hazard cache
tests/                  offline tests against a synthetic hazard store
```

## Roadmap

- [x] **M1:** flood engine (riverine + coastal), FLOPROS protection, uncertainty bands, CLI, tests
- [ ] **M2:** extreme heat (days above 35 °C → labour productivity and cooling cost), water stress
      score, Streamlit dashboard (upload, map, scenario comparison, per-asset drill-down)
- [ ] **M3:** adaptation what-ifs in the UI (raise asset, add defences), deployment to Streamlit
      Community Cloud

## Data sources and credits

| Data | Source | Licence |
|---|---|---|
| Flood depths | WRI Aqueduct Floods v2 (Ward et al., 2020), via the OS-Climate public mirror | CC BY 4.0 (WRI) |
| Flood protection | FLOPROS (Scussolini et al., 2016, NHESS 16), via OS-Climate | see source |
| Depth-damage curves | Huizinga, de Moel & Szewczyk (2017), *Global flood depth-damage functions*, EC JRC; tidy table from [OS-Climate physrisk](https://github.com/os-climate/physrisk) | JRC reuse policy; physrisk Apache-2.0 |
| Country boundaries | Natural Earth 1:110m | Public domain |
