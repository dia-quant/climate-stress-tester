# Climate Portfolio Stress Tester

**Live app: [climate-stress-tester.streamlit.app](https://climate-stress-tester.streamlit.app/)**
(opens with a one-page summary; [`?intro=off`](https://climate-stress-tester.streamlit.app/?intro=off)
goes straight to the dashboard, and
[`?portfolio=india`](https://climate-stress-tester.streamlit.app/?portfolio=india) opens on India's
thermal fleet)

How much could climate change cost a portfolio of power plants, and what would that do to the loans
secured on them? This tool takes a list of assets and open climate data and works through to the
numbers a credit analyst uses: expected annual loss, coverage ratios, a climate-adjusted rating and
lifetime expected credit loss, under physical climate scenarios (SSP2-4.5, SSP5-8.5) and the NGFS
transition scenarios.

**What it finds for India's large thermal plants** (168 plants, 214 GW;
[case study](docs/case-study-india-thermal-fleet.md)):

- Flood loss is concentrated. 33 plants show any loss, and ten of them carry 78% of it by 2080.
  Expected annual flood loss rises from 0.14% of the fleet's value today to 0.40% by 2080 under
  SSP5-8.5.
- Physical climate change barely touches today's loans: it grows mostly after 2050, and 20-year
  loans made today are repaid by 2045. It adds about 3 bps of lifetime loss (219 → 222 bps).
- The transition is what hurts, and contracts decide how much. Under the NGFS NDCs scenario lifetime
  loss reaches 1,208 bps; it would be 872 bps if every plant could pass carbon costs through
  long-term contracts, and 2,632 bps if none could.

Every input is either from a named public source or a stated assumption you can change in the
sidebar. It is a screening tool, not an underwriting model: see [Limitations](#limitations).

![Dashboard: global large power plants, SSP5-8.5 2080](docs/img/dashboard.png)

## Dashboard

```bash
pip install -e ".[app]"
streamlit run app/streamlit_app.py
```

- **Dashboard:** headline loss in money and % of value with its range, loss by hazard, where the
  uncertainty comes from, a map of assets shaded by loss, the most exposed assets, loss over time
  per scenario, and heat. Works for any scenario, horizon and metric (EAL, 1-in-100, 1-in-250).
- **Credit:** lifetime expected credit loss as today's loans amortise (or, as an option, as a
  constant book refinanced to 2080), expected loss year by year, the share still outstanding at each
  horizon, physical and transition cost, covenant breaches in a 1-in-100 year event, climate-adjusted
  rating migration, a transition sensitivity table (NGFS scenario × share of output sold under
  long-term contracts) and the loans driving the change.
  ![Credit tab: global large power plants, SSP5-8.5 2080](docs/img/credit.png)
- **Assets:** concentration chart (flagged assets in red), loss by hazard per asset, full table and
  CSV download.
- **Asset detail:** headline tiles, a plain-English explanation of the result built from the asset's
  own data (and what would firm it up), a loss heat map by horizon, the checks, and flood depth
  against return period with the defence design depth, which shows how protection erodes.
- **Heat:** change in work hours lost and in cooling demand, with model ranges.
- **Review & data quality:** summary tiles, a check matrix (one row per asset with an issue, one
  column per check, cells tinted by status), the flood defence standards in use, and the flagged
  assets. Raw messages sit in a collapsed audit section.
- **Nerd mode** (switch in the sidebar, or the hero on the website): the formulas, statistics and sources
  behind every figure, with the live numbers filled in. It is organised top down: a map of the whole model
  opens with the answer (lifetime credit loss) and breaks it into what it rests on (default probability, loss
  given default, exposure, then DSCR, costs and the hazard maths); each panel's maths says where it sits in
  that tree. The content is one file, `site/src/lib/nerd.json`, shared word for word with the Streamlit app (`main`).
- **What-ifs** (sidebar): one defence standard for every asset, raise chosen assets, change the
  default defences, damageable share or defence logic. Headline figures show the change.

Pick an included portfolio or upload your own CSV. Every chart has a table view.

```
$ stresstest data/portfolios/india_thermal_power_fleet.csv --year 2080 --transition current_policies

Portfolio damage, flood + cyclone wind, % of total value (EAL = expected annual loss)
scenario  horizon   EAL climate range all-source range 1-in-100 (sum) EAL under review
baseline baseline 0.24% 0.24% - 0.24%    0.13% - 0.27%          9.20%            0.06%
  ssp245     2080 0.41% 0.31% - 0.62%    0.19% - 0.64%         11.44%            0.16%
  ssp585     2080 0.53% 0.35% - 0.92%    0.22% - 0.94%         12.49%            0.24%
  ...
Credit (illustrative loan terms; transition: NGFS Current Policies; flagged assets excluded)
scenario  horizon outstanding expected credit loss physical cost / yr transition cost / yr  1-in-100 DSCR < 1.0x  LTV > 80%
baseline baseline        100%             49.0 bps        551,530,182                    0                    36          1
  ssp245     2080          0%               repaid        808,145,567        2,426,549,349                     0          0
  ssp585     2080          0%               repaid      1,043,351,975        2,426,549,349                     0          0

Lifetime expected credit loss (loans amortise from today to maturity)
       scenario lifetime EL default probability          loss
today's climate     219 bps               26.7% 3,203,472,020
         ssp245     253 bps               31.1% 3,714,441,788
         ssp585     255 bps               31.7% 3,731,574,810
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
| `--year 2050` | Horizons to print: 2030, 2050, 2080 (default: all; lifetime loss always uses every horizon) |
| `--protection flopros_min\|flopros_max\|none` | Default flood defences where the portfolio gives none |
| `--static-protection` | Keep defence return periods fixed under future climate (not recommended) |
| `--structure-share 0.6` | Damageable share of value where the portfolio leaves `structure_share` blank |
| `--transition current_policies` | NGFS Phase 5 carbon price scenario for the credit view (default none) |
| `--carbon-model GCAM` | NGFS model for carbon prices (default: median of the three models) |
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
| `capacity_mw`, `fuel` | no | Power plants: enables business interruption, heat/drought downtime and carbon cost. `fuel`: Coal, Gas, Oil, Nuclear |
| `cooling` | no | Power plants: `seawater`, `freshwater` or `dry`. Blank: seawater within 10 km of the coast, else freshwater. Only freshwater-cooled steam units face drought downtime |
| `loan_amount`, `loan_tenor_years`, `interest_rate` | no | Loan terms. Blank: sized to the lower of an LTV cap and a minimum DSCR (sidebar) |
| `loan_start_year` | no | Year the loan started amortising (default: today, 2025). Earlier starts have less left to repay |
| `annual_ebitda`, `tariff_per_mwh`, `capacity_factor` | no | Earnings inputs; defaults by fuel for power plants, a yield on value otherwise |
| `insured_share` | no | Share of physical damage covered by insurance |
| `annual_emissions_t` | no | tCO2 a year; overrides the plant estimate (generation × fuel emission factor) |
| `contracted_share` | no | Share of output sold under long-term contracts (PPAs), 0–1; sets the plant's carbon pass-through (default 0.87, India's market average) |

Other columns are carried through untouched.

## How it works

Each asset is sampled from open hazard maps at its coordinates; damage curves and flood defences
turn depth and wind speed into money, and downtime curves turn floods, heat and drought into days
offline. For power plants, NGFS Phase 5 carbon prices and fossil generation add a carbon cost, lost
output and retirement, oldest plants first. Each plant then backs one synthetic project-finance
loan: the annual cost comes out of its cash flow (DSCR, rating, PD) and out of its collateral value
(LTV, LGD), year by year until the loan is repaid.

The full method, with every formula and the scenario mapping, is in
[docs/methodology.md](docs/methodology.md) and in the dashboard's Method tab.

## Limitations

This is a **screening tool**, not an engineering or underwriting model.

- **Resolution.** Hazard grids are ~1 km and assets are points. Asset-level results are
  indicative; portfolio totals are more robust. Shoreline assets often fall on cells the flood maps
  mark as water; these are read from the nearest land cell within five cells (about 4.6 km) and
  listed as warnings, which can move a coastal plant from dry to material loss.
- **Flood defences** are the biggest single assumption (×8 on the India case study). FLOPROS gives
  every Indian plant the same 50-year standard, so supply `flood_protection_rp` where you can.
- **Missing hazards.** Rainfall-driven (pluvial) flooding is not modelled; in Indian cities it is
  often the main flood risk. Landslide and subsidence data are Europe-only and not used.
- **Credit inputs are partly assumptions.** Default probabilities come from Moody's long-run default
  rates and recovery is calibrated to Moody's project-finance recovery study, but loan terms, tariffs,
  margins and the DSCR thresholds of the master scale are illustrative. Replace them with real loan
  data and an institution's own scale before using any credit figure. Insurance defaults to
  none, so event-year covenant breaches are a gross, before-insurance view.
- **Cyclone damage curves** come from building losses and probably overstate damage to engineered
  plants. The range uses the paper's alternative calibration, which is usually milder.
- **Transition ranks plants by age only.** Plants close in order of commissioning year; real
  closures also follow efficiency, contracts and local grid needs. The age profile is GPPD's (data to
  about 2020; 38% of the global portfolio has no year and follows the fleet average). Under the
  ambitious NGFS scenarios unabated coal is phased out before today's loans are repaid and most coal
  loans default somewhere in their life: read that as "stranded", not as a precise loss.
- **Lifetime credit is a run-off view by default.** Today's loans amortise and are not replaced,
  defaults are independent across loans and years, and each year's PD comes from the one-year master
  scale. The constant-book option refinances each loan at maturity to 2080, which brings in climate
  change after today's loans are repaid, but it is still today's borrowers on today's terms: no new
  plants, repricing or changes in lending policy.
- **Pass-through is a judgement.** The 80% / 30% split and the contracted share drive most of the
  transition loss (on the India fleet under NDCs, from 872 bps if every plant sold on contracts to
  2,632 bps if none did). Set them per plant from PPA terms where possible.
- **Model disagreement.** The five riverine climate models disagree on direction at some sites,
  so the median can fall between horizons or sit lower under SSP5-8.5 than SSP2-4.5 for one asset.
  That reflects the source data, not an error; the climate band shows the disagreement.
- **Mixed hazard eras.** Floods use CMIP5 (RCPs), heat and drought CMIP6, wind IRIS (to 2050,
  held flat after). Scenario labels pair them by nearest pathway.
- **Single-asset view.** Supply chains, grid outages and correlated defaults are out of scope.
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
  hazards/wind.py    IRIS cyclone wind datasets and Eberenz impact functions
  downtime.py        WRI flood depth -> plant downtime curve
  plant_risk.py      heat and drought downtime for power plants
  screening.py       wildfire and hail screening levels
  credit.py          collateral, LTV, DSCR, climate-adjusted ratings, lifetime expected loss, migration
  transition.py      carbon cost under NGFS Phase 5 carbon price paths
  quality.py         check matrix and plain-English explanations
  engine.py          runs the pipeline, review flags
  __main__.py        CLI
app/                    Streamlit dashboard (the lab: uploads and adaptation what-ifs)
site/                   static website for GitHub Pages: same views, credit model in TypeScript, WebGL globe
scripts/                cache prefetch, power plant portfolios, NGFS data, fleet age profile, website data export
data/                   portfolios, reference data, hazard cache
docs/                   methodology, case study, screenshots
tests/                  offline tests against a synthetic hazard store
```

## Not done yet

- Rainfall-driven (pluvial) flooding, which is often the main flood risk in Indian cities.
- A backtest against observed losses at these plants.
- Correlated defaults and a spatial event set, for a true portfolio tail loss.
- Plant-level closure order by efficiency and contract, not age alone.

## Data sources and credits

| Data | Source | Licence |
|---|---|---|
| Flood depths | WRI Aqueduct Floods v2 (Ward et al., 2020), via the OS-Climate public mirror | CC BY 4.0 (WRI) |
| Flood protection | FLOPROS (Scussolini et al., 2016, NHESS 16), via OS-Climate | see source |
| Depth-damage curves | Huizinga, de Moel & Szewczyk (2017), *Global flood depth-damage functions*, EC JRC; tidy table from [OS-Climate physrisk](https://github.com/os-climate/physrisk) | JRC reuse policy; physrisk Apache-2.0 |
| Heat indicators | OS-Climate chronic heat indicators (work loss, cooling degree days) from NEX-GDDP-CMIP6 | see source |
| Power plants, fleet age profile | WRI Global Power Plant Database v1.3.0 | CC BY 4.0 |
| Plant downtime curves | Luo et al. (2023), WRI working paper doi:10.46830/wriwp.21.00060; table via OS-Climate physrisk | see source; physrisk Apache-2.0 |
| Cyclone wind | IRIS (Sparks & Toumi), via OS-Climate | see source |
| Cyclone damage | Eberenz, Lüthi & Bresch (2021), NHESS 21; table via OS-Climate physrisk | CC BY 4.0 (paper); physrisk Apache-2.0 |
| Carbon prices, fossil generation | NGFS Climate Scenarios Phase 5 (Nov 2024), `Price|Carbon` and `Secondary Energy|Electricity|{Coal,Gas,Oil}|w/o CCS` from the NGFS Scenario Explorer hosted by IIASA; prices converted with US BLS CPI-U | see source (attribution required) |
| Default probabilities | Moody's, *Corporate Default and Recovery Rates, 1920–2006*, Exhibit 25 (one-year rates by letter rating, 1983–2006; [`moodys_default_rates_1983_2006.csv`](data/reference/moodys_default_rates_1983_2006.csv)) | see source |
| Contracted vs open-market sales | CERC, *Report on Short-Term Power Market in India: 2024-25* (Economics Division): short-term transactions 13.03% of total generation | see source |
| Recovery calibration | Moody's, *Default and recovery rates for project finance bank loans, 1983–2018* (Aug 2020): average ultimate recovery 79.5% (Moody's basis) | see source |
| Drought, air temperature | OS-Climate indicators from NEX-GDDP-CMIP6 (SPEI, days above thresholds) | see source |
| Wildfire, hail | Jupiter Intelligence indicators in the OS-Climate public bucket | check terms before commercial use |
| Country boundaries | Natural Earth 1:110m | Public domain |

## Licence

The code is released under the [MIT License](LICENSE). The data in `data/` and the sources listed
above keep their own licences and terms.
