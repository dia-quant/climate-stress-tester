# Climate Portfolio Stress Tester

**Live app: [climate-stress-tester.streamlit.app](https://climate-stress-tester.streamlit.app/)** (opens with a one-page summary;
[`?intro=off`](https://climate-stress-tester.streamlit.app/?intro=off) goes straight to the dashboard)

Estimate how climate risk translates into losses and credit risk for a global portfolio of real
assets, today and under future scenarios:

- **Physical damage:** riverine and coastal flood and tropical cyclone wind, as **expected annual
  loss (EAL)** and **1-in-100 / 1-in-250 year event losses**, with uncertainty broken down by source.
- **Business interruption** for power plants: downtime from floods, hot air and drought.
- **Credit translation:** collateral haircut, LTV, DSCR, rating migration and expected credit loss,
  with **transition risk** (carbon cost under the NGFS Phase 5 scenarios) alongside physical risk.
- **Screening levels** for wildfire and hail, and heat impacts on labour and cooling demand.

> **Status:** milestones 1–3 done. The engine, the CLI and a Streamlit dashboard work end to end
> on two real portfolios of power plants ([case study](docs/case-study-india-thermal-fleet.md)).
> See [Roadmap](#roadmap).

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
- **Credit:** lifetime expected credit loss as today's loans amortise (or, as an option, as a
  constant book refinanced at maturity to 2080), expected loss year by year, the share still outstanding at each horizon, physical and transition cost,
  covenant breaches in a 1-in-100 year event, a climate-adjusted rating-migration heat map, a transition sensitivity
  map (NGFS scenario × share of output sold under long-term contracts) and the loans driving the change. Loan and transition assumptions sit in the sidebar.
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
| `--year 2050` | Horizons: 2030, 2050, 2080 (default: all; 2030 is always computed) |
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
   - **Riverine:** today's observed-weather baseline, after the bias correction below.

   **Riverine bias correction.** Aqueduct's riverine baseline is driven by observed weather (WATCH,
   1980), while its projections come from five climate models that have no historical run of
   their own. Compared raw, the models' bias looks like climate change: at many sites they start
   out drier than observed, and risk appears to fall by 2030. We use the change-factor (delta)
   method instead. Each future depth is today's depth plus that model's own change in depth since
   its 2030 run, for every return period. So every model starts from today's baseline in 2030 and
   adds only its own projected change after that. Change between 1980 and 2030 cannot be separated
   from model bias in this data and is taken as zero, which understates near-term risk slightly.
   ![Budge Budge: today's 50-year flood depth is reached by about the 1-in-9 year flood by 2080](docs/img/depth_curve.png)

4. **Metrics** ([`eal.py`](stresstest/eal.py)):
   - **EAL** uses the trapezoidal rule over exceedance probability, with a flat tail beyond the
     1000-year event and no loss from events more frequent than the 2-year event.
   - **Event losses** are the loss in the 1-in-100 and 1-in-250 year flood, zero where defences
     hold. Portfolio event losses are the sum over assets, an upper bound that assumes all assets
     flood in the same year. A true portfolio PML needs a spatially correlated event set.
5. **Uncertainty** ([`uncertainty.py`](stresstest/uncertainty.py)):
   - **Climate:** the spread across climate models (10th–90th percentile of 5 riverine GCMs) and
     sea-level percentiles (coastal). Because of the bias correction, the riverine spread starts at
     zero in 2030 and widens after it.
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
7. **Tropical cyclone wind** ([`hazards/wind.py`](stresstest/hazards/wind.py)). IRIS peak wind
   speeds for 10–1000 year return periods (today and 2050 per SSP; 2030 interpolated, 2080 held at
   2050) with the regionally calibrated impact functions of Eberenz et al. (2021). Wind damage joins
   flood damage in every loss metric and in the all-hazard total.
8. **Power-plant downtime.** Days of lost generation a year:
   - **Flood:** WRI's depth-to-downtime curve for thermal plants (Luo et al., 2023), with defences
     and floor height applied as for damage.
   - **Hot air** ([`plant_risk.py`](stresstest/plant_risk.py)): each plant's design temperature is
     the 90th percentile of its own climate model's historical run; time above it costs a published
     share of output (gas turbines more than steam units).
   - **Drought:** months below SPEI drought thresholds cost freshwater-cooled steam units a published
     share of output. Gas turbines and seawater- or dry-cooled units are exempt.
9. **Screening** ([`screening.py`](stresstest/screening.py)). Wildfire probability and large-hail
   days, as levels from Very Low to Very High. No damage model, so they stay out of money figures.
10. **Credit translation** ([`credit.py`](stresstest/credit.py)). Each asset is the collateral and
    cash-flow source of one loan.
    - **Annual climate cost** = expected damage (net of insurance) + downtime × earnings lost per
      day offline (+ carbon cost, below).
    - **Collateral haircut** = annual cost capitalised over the asset's remaining life. **LTV** =
      loan / (value − haircut).
    - **DSCR** = (EBITDA − annual cost) / debt service, for an average year and for the 1-in-100
      year event year.
    - **Climate-adjusted rating and PD.** The rating is DSCR-implied: the average-year DSCR after climate
      and transition costs, on a master scale whose PDs are Moody's long-run one-year default rates
      (1983–2006) for the matching rating; the DSCR thresholds are a judgement. It is not an agency rating; **expected loss**
      = PD × LGD × exposure, with LGD rising as the haircut cuts recoverable value.
    - Loans without terms are sized as a project-finance lender would: the lower of an LTV cap and
      the debt a minimum DSCR supports.
    - **Loans amortise** with level payments from today (or `loan_start_year`), so a 20-year loan
      is repaid by 2045. Horizon figures (migration, breaches, LTV) cover only loans still
      outstanding then.
    - **Lifetime expected loss** follows each loan year by year to repayment. Each year's cost is
      the physical cost interpolated between horizons plus the transition cost on the NGFS five-year
      grid; it sets that year's DSCR, PD and LGD on the balance still owed. Lifetime EL = Σ survival ×
      PD × LGD × balance, discounted at the loan rate; lifetime PD = 1 − Π(1 − PD). A reference
      path holds today's physical climate with no transition, so the difference is the cost of
      climate change and transition.
    - **Constant book (option).** Each loan is refinanced at maturity instead of repaid, so its
      balance stays at the original amount every year to 2080; defaulted loans are not replaced. This
      shows what staying lent to these plants costs as the climate changes after today's loans mature.
11. **Transition risk** ([`transition.py`](stresstest/transition.py)). Everything comes from the
    **NGFS Climate Scenarios Phase 5** (November 2024) for all seven scenarios, from the NGFS Scenario
    Explorer ([`ngfs_phase5_carbon_price.csv`](data/reference/ngfs_phase5_carbon_price.csv),
    [`ngfs_phase5_generation.csv`](data/reference/ngfs_phase5_generation.csv), rebuilt by
    [`fetch_ngfs.py`](scripts/fetch_ngfs.py)):
    - **Carbon price**, converted from 2010 to 2024 US dollars with the US consumer price index.
      Today carries no carbon price.
    - **Utilisation.** Fossil plants run less as their fuel's unabated generation (coal, gas or oil
      without carbon capture) falls in the scenario: a plant's output is that generation relative to
      2025, capped at today's level (growth is served by new plants).
    - **Annual transition cost** = today's EBITDA − max(contribution margin × utilisation − carbon
      cost − fixed costs, 0), with carbon cost = emissions × utilisation × price × (1 − pass-through
      to tariffs). **Pass-through** depends on how the plant sells its power: 80% of the carbon cost on
      output sold under long-term contracts (regulated tariffs that can carry a change-in-law cost)
      and 30% on open-market sales, blended by the plant's contracted share (default 87%, since short-term
      sales were 13% of India's generation in 2024-25 per CERC). All three are sidebar settings and
      judgements, not measured values. Fixed costs stay as output falls, so a plant losing a quarter of its output loses
      about a third of its EBITDA. A plant that can no longer cover its fixed costs retires: it runs
      at zero, emits nothing and loses today's whole EBITDA, rather than running at a loss.
    - **Oldest plants close first** (default). Each plant is placed in its national (or world) fleet
      by commissioning year, using the capacity-by-year profile of the WRI Global Power Plant Database
      ([`fleet_age_profile.csv`](data/reference/fleet_age_profile.csv), built by
      [`build_fleet_age_profile.py`](scripts/build_fleet_age_profile.py)). When the fleet's output
      falls by a share c, its oldest c of capacity closes; newer plants keep today's output. A plant
      with no commissioning year follows the fleet average, its expected outcome. The sidebar can
      switch to every plant running less by the same share, or to today's output (carbon cost only).

    Assets in India use India's figures, others the world's (MESSAGEix-GLOBIOM reports South Asia,
    used as India's proxy). Prices and volumes always come from the same NGFS model. The central case
    is, for each scenario, the model (GCAM, MESSAGEix-GLOBIOM or REMIND-MAgPIE) whose run gives the
    median lifetime loss for the portfolio at the chosen settings; every year and every plant then
    follows that one run. The transition sensitivity table holds each scenario's run fixed across
    pass-through levels, so more pass-through never raises the loss. Each model can also be chosen on
    its own.
12. **Review flags.** An asset is flagged rather than trusted when the baseline 2-year flood puts
    more than 0.1 m of water above floor level with no defence (chronic flooding or a mislocated
    point), when its EAL exceeds 5% of value a year in any scenario, or when heat and drought
    downtime exceeds 30 days a year (usually the drought index misbehaving in a desert). Flagged
    assets are left out of credit totals by default.

### Scenarios

| Here | Flood data actually used |
|---|---|
| `baseline` | Historical: riverine WATCH 1960–1999 (centred 1980); coastal present day |
| `ssp245` | RCP4.5 |
| `ssp585` | RCP8.5 |

Aqueduct Floods predates CMIP6, so the flood layers are RCP-based. The labels pair each RCP with
its nearest SSP so they line up with the CMIP6 heat, drought and wind layers.

**NGFS mapping** (by end-of-century warming): SSP2-4.5 (≈2.7 °C, IPCC AR6) sits with NGFS "Hot
House World" (Current Policies, NDCs). SSP5-8.5 (≈4.4 °C) is a severe physical stress beyond every
NGFS scenario. The orderly NGFS scenarios stay under 2 °C, near SSP1-2.6, which Aqueduct Floods does
not provide, so the transition scenario is chosen separately from the physical one.

## Limitations (read before quoting numbers)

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
app/                    Streamlit dashboard and its charts
scripts/                cache prefetch, power plant portfolios, NGFS data, fleet age profile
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
- [x] **M3:** credit translation (collateral haircut, LTV, DSCR, rating migration, expected loss),
      business interruption for power plants (flood, heat, drought), cyclone wind, wildfire and hail
      screening, transition risk and NGFS scenario mapping
- [x] **NGFS Phase 5 transition:** carbon prices and fossil generation for India and the world, three
      models; plants run less and retire as their fuel's generation falls
- [x] **Oldest-first retirement** against each national fleet's age profile
- [x] **Amortising loans** with lifetime expected loss and a run-off view by year
- [x] **Shoreline snapping:** water-cell assets read from the nearest land cell
- [x] **Pass-through by contract** and a **constant-book** lifetime view
- [ ] **Later:** pluvial flood, backtesting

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
