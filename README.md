# Climate Portfolio Stress Tester

Estimate how physical climate hazards translate into losses for a global portfolio of real
assets, today and under future climate scenarios: flood **expected annual loss (EAL)** and
**1-in-100 / 1-in-250 year event losses**, with uncertainty broken down by source, plus heat impacts
on labour productivity and cooling demand.

> **Status:** milestones 1 and 2 done. The flood and heat engines, the CLI and a Streamlit
> dashboard work end to end, and the tool has been applied to a real portfolio of 168 Indian power
> plants ([case study](docs/case-study-india-thermal-fleet.md)). See [Roadmap](#roadmap).

![Dashboard: global large power plants, SSP5-8.5 2080](docs/img/dashboard.png)

## Dashboard

```bash
pip install -e ".[app]"
streamlit run app/streamlit_app.py
```

- **Dashboard:** a one-page report in an editorial style. Numbers at a glance (loss in money and
  % of value, all-source range, exposed assets, review flags), loss by hazard, where the
  uncertainty comes from, a map of assets shaded by loss, the most exposed assets, loss over time
  per scenario, and heat. Works for any scenario, horizon and metric (EAL, 1-in-100, 1-in-250).
- **Assets:** concentration chart (flagged assets in red), loss by hazard per asset, full table and
  CSV download.
- **Asset detail:** headline tiles, a plain-English explanation of the result built from the asset's
  own data (and what would firm it up), a loss heat map by horizon, the checks, and flood depth
  against return period with the defence design depth, which shows how protection erodes.
- **Heat:** change in work hours lost and in cooling demand, with model ranges.
- **Review & data quality:** summary tiles, a check matrix (one row per asset with an issue, one
  column per check, cells tinted by status), the flood defence standards in use, and the flagged
  assets. Raw messages sit in a collapsed audit section.
- **What-ifs** (sidebar): one defence standard for every asset, raise chosen assets, change the
  default defences, damageable share or defence logic. Headline figures show the change.

Pick an included portfolio or upload your own CSV. Every chart has a table view.

```
$ stresstest data/portfolios/india_thermal_power_fleet.csv

Portfolio: 168 assets, total value 261,032,054,000
Protection: FLOPROS minimum estimate (conservative), defence heights fixed at baseline

Portfolio flood loss, % of total value (EAL = expected annual loss)
scenario  horizon   EAL climate range all-source range 1-in-100 (sum) EAL under review
baseline baseline 0.10% 0.10% - 0.10%    0.05% - 0.12%          5.05%            0.02%
  ssp245     2080 0.21% 0.13% - 0.50%    0.07% - 0.50%          4.49%            0.11%
  ssp585     2050 0.13% 0.07% - 0.27%    0.04% - 0.28%          3.47%            0.06%
  ssp585     2080 0.25% 0.13% - 0.69%    0.07% - 0.70%          5.11%            0.12%
  ...
EAL uncertainty by source (ssp585 2080), % of total value
       source   low central  high
      climate 0.13%   0.25% 0.69%
vulnerability 0.14%   0.25% 0.35%
   protection 0.16%   0.25% 0.25%
     combined 0.07%   0.25% 0.70%

Flagged for review (4 assets):
  IND0000485 Uran Gt: expected annual loss up to 18.2% of value per year (threshold 5%)
  ...
```

## Quick start

```bash
pip install -e ".[dev]"
stresstest data/portfolios/india_thermal_power_fleet.csv --out results.csv   # or: python -m stresstest ...
pytest
```

| Flag | Meaning |
|---|---|
| `--scenario ssp245 --scenario ssp585` | Scenarios to run (default: both) |
| `--year 2050` | Horizons: 2030, 2050, 2080 (default: all; 2030 is always computed) |
| `--protection flopros_min\|flopros_max\|none` | Default flood defences where the portfolio gives none |
| `--static-protection` | Keep defence return periods fixed under future climate (not recommended) |
| `--structure-share 0.6` | Damageable share of value where the portfolio leaves `structure_share` blank |
| `--no-heat` | Skip the heat indicators |
| `--out results.csv` | Per-asset results for every hazard, scenario, horizon and metric |

Two real portfolios are included, both built from the WRI Global Power Plant Database by
`scripts/build_power_portfolio.py`. Their hazard values ship in `data/cache/`, so both run offline:

- `data/portfolios/india_thermal_power_fleet.csv`: 168 Indian coal, gas and nuclear plants of
  500 MW and above.
- `data/portfolios/global_large_power_plants.csv`: 239 coal, gas, oil and nuclear plants of
  2,500 MW and above in 32 countries (India excluded; it has its own portfolio).

Plant values are replacement-cost estimates (capacity × an assumed capital cost per kW). The
dashboard offers every CSV in `data/portfolios/`, so adding a portfolio needs no code change.

For a new portfolio, values are fetched on first use (about 10–15 s) and cached. To prefetch:
`python scripts/build_cache.py my_portfolio.csv`.

### Portfolio format

| Column | Required | Description |
|---|---|---|
| `asset_id` | yes | Unique identifier |
| `lat`, `lon` | yes | WGS84 decimal degrees |
| `value` | yes | Asset value (any currency; results are in the same unit) |
| `asset_type` | yes | `residential`, `commercial`, `industrial`, `transport`, `infrastructure`, `agriculture` |
| `name` | no | Display name |
| `structure_share` | no | Share of `value` that floods can damage (structure and contents, not land), in (0, 1]. Default 1 |
| `elevation_m` | no | Ground floor height above surrounding ground (m); subtracted from flood depth |
| `flood_protection_rp` | no | Design standard of flood defences as a return period (years); overrides FLOPROS |
| `work_intensity` | no | `low`, `medium`, `high` or `none`, for heat stress. Default by asset type (office → low, industrial → medium, infrastructure/agriculture → high, residential → none) |
| `annual_labour_cost`, `annual_cooling_cost` | no | Annual costs, so heat impacts can be shown in money |
| `currency` | no | ISO code of `value` and cost columns, one per portfolio (default USD) |

Other columns are carried through untouched.

## Method

```
asset (lat, lon) ──► hazard: flood depth at 9 return periods (2 to 1000 y), per scenario / horizon / model
                 ──► damage: JRC depth-damage curve (asset type, continent) × damageable value
                 ──► defences: design height held fixed → effective protection in each future climate
                 ──► metrics: EAL, 1-in-100 and 1-in-250 year event loss
                 ──► uncertainty: climate, vulnerability and protection ranges, combined
                 ──► review flags: chronic flooding, implausibly high EAL
```

1. **Hazard.** WRI Aqueduct Floods v2 gives inundation depth on a global ~1 km grid for return
   periods from 2 to 1000 years. Riverine projections come from 5 CMIP5 climate models and coastal
   projections from 3 sea-level-rise percentiles (5th, 50th, 95th), including land subsidence.
2. **Vulnerability.** JRC global depth-damage functions (Huizinga et al., 2017) give the damaged
   fraction by depth, continent and asset class. The fraction applies to
   `value × structure_share`, because the curves are calibrated on construction cost, not on
   market value including land.
3. **Flood defences.** By default the design standard is the FLOPROS minimum estimate for the
   location; `flood_protection_rp` overrides it. A defence is built to a height, so we read the
   flood depth at the design standard and find which event first exceeds that depth in each future
   climate. A defence designed for today's 100-year flood may only hold back the 25-year flood by
   2080. The design height is read from:
   - **Coastal:** the historical baseline, which comes from the same model chain as the
     projections.
   - **Riverine:** each climate model's own 2030 run. The riverine baseline is built from observed
     weather while projections come from climate models, so comparing the two would count model
     bias as climate change. This ignores any change before 2030, so it understates risk slightly.
   ![Budge Budge: today's 50-year flood depth is reached by about the 1-in-9 year flood by 2080](docs/img/depth_curve.png)

4. **Metrics** ([`eal.py`](stresstest/eal.py)):
   - **EAL** uses the trapezoidal rule over exceedance probability, with a flat tail beyond the
     1000-year event and no loss from events more frequent than the 2-year event.
   - **Event losses** are the loss in the 1-in-100 and 1-in-250 year flood, zero where defences
     hold. Portfolio event losses are the sum over assets, an upper bound that assumes all assets
     flood in the same year. A true portfolio PML needs a spatially correlated event set.
5. **Uncertainty** ([`uncertainty.py`](stresstest/uncertainty.py)):
   - **Climate:** the spread across climate models (10th–90th percentile of 5 riverine GCMs) and
     sea-level percentiles (coastal).
   - **Vulnerability:** JRC curves at mean ± 1 standard deviation.
   - **Protection:** FLOPROS maximum vs minimum.
   - **Combined:** each source's deviation from the central estimate, added in quadrature as if
     the sources were independent.
6. **Heat** ([`heat.py`](stresstest/heat.py)). Two OS-Climate indicators from 6 CMIP6 climate
   models each:
   - **Work hours lost to heat stress** at the asset's work intensity (to 2050).
   - **Cooling degree days above 18 °C** (to 2080).

   Each model's projection is compared with that model's own historical run, so model bias
   cancels out. The grid is ~25 km. The work-loss indicator assumes un-cooled conditions, so it
   overstates losses at air-conditioned sites. Heat is reported in money only where the portfolio
   gives annual labour or cooling costs.
7. **Review flags.** An asset is flagged rather than trusted when the baseline 2-year flood puts
   more than 0.1 m of water above floor level with no defence (chronic flooding or a mislocated
   point), or when its EAL exceeds 5% of value a year in any scenario.

### Scenarios

| Here | Flood data actually used |
|---|---|
| `baseline` | Historical: riverine WATCH 1960–1999 (centred 1980); coastal present day |
| `ssp245` | RCP4.5 |
| `ssp585` | RCP8.5 |

Aqueduct Floods predates CMIP6, so the flood layers are RCP-based. The labels pair each RCP with
its nearest SSP so they line up with the CMIP6 heat and water layers planned next. Supervisory
work would map to NGFS scenarios instead.

## Limitations (read before quoting numbers)

This is a **screening tool**, not an engineering or underwriting model.

- **Resolution.** Hazard grids are ~1 km and assets are points. Asset-level results are
  indicative; portfolio totals are more robust. Shoreline assets often fall on water pixels and are
  reported as warnings.
- **Flood defences** are the biggest single assumption (×8 on the India case study). FLOPROS gives
  every Indian plant the same 50-year standard, so supply `flood_protection_rp` where you can.
- **Missing hazards.** Rainfall-driven (pluvial) flooding, cyclone wind and water stress are not
  modelled yet. In Indian cities pluvial flooding is often the main flood risk.
- **Baseline vs. models.** Riverine EAL still compares observed-weather baseline levels with
  climate-model projections, which is why some 2030 results sit below the baseline.
- **Damage only.** Business interruption, supply chains and insurance are out of scope.
- **No backtest** against observed losses yet.

## Project layout

```
stresstest/
  config.py          scenarios, horizons, dataset naming
  zarr_http.py       reads points from remote Zarr v2 arrays (only the chunks needed)
  cache.py           local Parquet cache of hazard values at asset locations
  hazards/flood.py   Aqueduct riverine and coastal datasets per scenario, horizon and member
  protection.py      FLOPROS defaults and fixed-height (dynamic) protection
  damage.py          JRC depth-damage curves, with ±1 sd variants
  regions.py         asset → continent (Natural Earth)
  eal.py             expected annual loss and event loss
  uncertainty.py     ensemble bands and source decomposition
  hazards/heat.py    CMIP6 work-loss and cooling-degree-day datasets per model
  heat.py            heat metrics, model-consistent changes, optional money
  engine.py          runs the pipeline, review flags
  __main__.py        CLI
app/                    Streamlit dashboard and its charts
scripts/                cache prefetch, India power fleet portfolio builder
data/                   portfolios, reference data, hazard cache
docs/                   case study
tests/                  offline tests against a synthetic hazard store
```

## Roadmap

- [x] **M1:** flood engine (riverine + coastal), FLOPROS protection, uncertainty bands, CLI, tests
- [x] **Methodology hardening:** fixed-height defences, damageable value share, chronic-flood and
      high-EAL review flags, uncertainty by source, 1-in-100 / 1-in-250 event losses, real-portfolio
      case study
- [x] **M2:** heat (work hours lost, cooling demand), Streamlit dashboard with what-ifs
- [ ] **M3:** credit translation (collateral haircut, loan-to-value, business interruption for power
      plants), NGFS scenario mapping, deployment to Streamlit Community Cloud
- [ ] **Later:** pluvial flood, cyclone wind, water stress and cooling-water temperature for thermal
      plants, flood baseline bias correction, nearest-land snapping for shoreline assets

## Data sources and credits

| Data | Source | Licence |
|---|---|---|
| Flood depths | WRI Aqueduct Floods v2 (Ward et al., 2020), via the OS-Climate public mirror | CC BY 4.0 (WRI) |
| Flood protection | FLOPROS (Scussolini et al., 2016, NHESS 16), via OS-Climate | see source |
| Depth-damage curves | Huizinga, de Moel & Szewczyk (2017), *Global flood depth-damage functions*, EC JRC; tidy table from [OS-Climate physrisk](https://github.com/os-climate/physrisk) | JRC reuse policy; physrisk Apache-2.0 |
| Heat indicators | OS-Climate chronic heat indicators (work loss, cooling degree days) from NEX-GDDP-CMIP6 | see source |
| Power plants | WRI Global Power Plant Database v1.3.0 | CC BY 4.0 |
| Country boundaries | Natural Earth 1:110m | Public domain |
