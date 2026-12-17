# Methodology

How the stress tester turns a list of assets into losses and credit metrics. The dashboard's
Method tab shows this page. Limitations are in the [README](../README.md#limitations).


```
asset (lat, lon, value, plant data)
  ├─ physical:   flood depth and wind speed by return period ─► damage curves, defences ─► EAL, event loss
  │              flood, heat and drought ─► days offline ─► lost earnings
  ├─ transition: NGFS carbon price and fossil generation ─► carbon cost, lost output, retirement
  └─ credit:     annual cost ─► DSCR ─► climate-adjusted rating, PD;  haircut ─► LTV, LGD
                 ─► expected loss at each horizon and over each loan's life
```

1. **Hazard.** WRI Aqueduct Floods v2 gives inundation depth on a global ~1 km grid for return
   periods from 2 to 1000 years. Riverine projections come from 5 CMIP5 climate models and coastal
   projections from 3 sea-level-rise percentiles (5th, 50th, 95th), including land subsidence. A
   point that falls on a cell the maps mark as water (common for shoreline plants at 1 km) is read
   from the nearest land cell within five cells, about 4.6 km, and the move is listed as a warning.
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
   ![Budge Budge: today's 50-year flood depth is reached by about the 1-in-9 year flood by 2080](img/depth_curve.png)

4. **Metrics** ([`eal.py`](../stresstest/eal.py)):
   - **EAL** uses the trapezoidal rule over exceedance probability, with a flat tail beyond the
     1000-year event and no loss from events more frequent than the 2-year event.
   - **Event losses** are the loss in the 1-in-100 and 1-in-250 year flood, zero where defences
     hold. Portfolio event losses are the sum over assets, an upper bound that assumes all assets
     flood in the same year. A true portfolio PML needs a spatially correlated event set.
5. **Uncertainty** ([`uncertainty.py`](../stresstest/uncertainty.py)):
   - **Climate:** the spread across climate models (10th–90th percentile of 5 riverine GCMs) and
     sea-level percentiles (coastal). Because of the bias correction, the riverine spread starts at
     zero in 2030 and widens after it.
   - **Vulnerability:** JRC curves at mean ± 1 standard deviation.
   - **Protection:** FLOPROS maximum vs minimum.
   - **Combined:** each source's deviation from the central estimate, added in quadrature as if
     the sources were independent.
6. **Heat** ([`heat.py`](../stresstest/heat.py)). Two OS-Climate indicators from 6 CMIP6 climate
   models each:
   - **Work hours lost to heat stress** at the asset's work intensity (to 2050).
   - **Cooling degree days above 18 °C** (to 2080).

   Each model's projection is compared with that model's own historical run, so model bias
   cancels out. The grid is ~25 km. The work-loss indicator assumes un-cooled conditions, so it
   overstates losses at air-conditioned sites. Heat is reported in money only where the portfolio
   gives annual labour or cooling costs.
7. **Tropical cyclone wind** ([`hazards/wind.py`](../stresstest/hazards/wind.py)). IRIS peak wind
   speeds for 10–1000 year return periods (today and 2050 per SSP; 2030 interpolated, 2080 held at
   2050) with the regionally calibrated impact functions of Eberenz et al. (2021). Wind damage joins
   flood damage in every loss metric and in the all-hazard total.
8. **Power-plant downtime.** Days of lost generation a year:
   - **Flood:** WRI's depth-to-downtime curve for thermal plants (Luo et al., 2023), with defences
     and floor height applied as for damage.
   - **Hot air** ([`plant_risk.py`](../stresstest/plant_risk.py)): each plant's design temperature is
     the 90th percentile of its own climate model's historical run; time above it costs a published
     share of output (gas turbines more than steam units).
   - **Drought:** months below SPEI drought thresholds cost freshwater-cooled steam units a published
     share of output. Gas turbines and seawater- or dry-cooled units are exempt.
9. **Screening** ([`screening.py`](../stresstest/screening.py)). Wildfire probability and large-hail
   days, as levels from Very Low to Very High. No damage model, so they stay out of money figures.
10. **Credit translation** ([`credit.py`](../stresstest/credit.py)). Each asset is the collateral and
    cash-flow source of one loan.
    - **Annual climate cost** = expected damage (net of insurance) + downtime × earnings lost per
      day offline (+ carbon cost, below).
    - **Collateral haircut** = annual cost capitalised over the asset's remaining life. **LTV** =
      loan / (value − haircut).
    - **DSCR** = (EBITDA − annual cost) / debt service, for an average year and for the 1-in-100
      year event year.
    - **Climate-adjusted rating and PD.** The rating is DSCR-implied: the average-year DSCR after
      climate and transition costs, on a master scale whose PDs are Moody's long-run one-year default
      rates (1983–2006) for the matching rating. The DSCR thresholds are a judgement, and the rating is
      not an agency rating. **Expected loss** = PD × LGD × exposure, with LGD rising as the haircut
      cuts recoverable value. Recovery (46.5%) is set so a typical new loan has Moody's average
      project-finance LGD of about 20%.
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
11. **Transition risk** ([`transition.py`](../stresstest/transition.py)). Everything comes from the
    **NGFS Climate Scenarios Phase 5** (November 2024) for all seven scenarios, from the NGFS Scenario
    Explorer ([`ngfs_phase5_carbon_price.csv`](../data/reference/ngfs_phase5_carbon_price.csv),
    [`ngfs_phase5_generation.csv`](../data/reference/ngfs_phase5_generation.csv), rebuilt by
    [`fetch_ngfs.py`](../scripts/fetch_ngfs.py)):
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
      sales were 13% of India's generation in 2024-25 per CERC). The two rates are judgements, not
      measured values, and all three are sidebar settings. Fixed costs stay as output falls, so a
      plant losing a quarter of its output loses about a third of its EBITDA. A plant that can no
      longer cover its fixed costs retires: it runs at zero, emits nothing and loses today's whole
      EBITDA, rather than running at a loss. Days already lost to floods, heat and drought count
      against it in that test.
    - **Oldest plants close first** (default). Each plant is placed in its national (or world) fleet
      by commissioning year, using the capacity-by-year profile of the WRI Global Power Plant Database
      ([`fleet_age_profile.csv`](../data/reference/fleet_age_profile.csv), built by
      [`build_fleet_age_profile.py`](../scripts/build_fleet_age_profile.py)). When the fleet's output
      falls by a share c, its oldest c of capacity closes; newer plants keep today's output. A plant
      with no commissioning year follows the fleet average, its expected outcome. The sidebar can
      switch to every plant running less by the same share, or to today's output (carbon cost only).

    Assets in India use India's figures, others the world's (MESSAGEix-GLOBIOM reports South Asia,
    used as India's proxy). Prices and volumes always come from the same NGFS model. The central case
    is, for each scenario, the model (GCAM, MESSAGEix-GLOBIOM or REMIND-MAgPIE) whose run gives the
    median lifetime loss for the portfolio at the chosen settings; every year and every plant then
    follows that one run. The transition sensitivity table holds each scenario's run fixed across
    its columns, so more pass-through never raises the loss. Each model can also be chosen on
    its own.
12. **Review flags.** An asset is flagged rather than trusted when the baseline 2-year flood puts
    more than 0.1 m of water above floor level with no defence (chronic flooding or a mislocated
    point), when its EAL exceeds 5% of value a year in any scenario, or when heat and drought
    downtime exceeds 30 days a year (usually the drought index misbehaving in a desert). Flagged
    assets are left out of credit totals by default.

## Scenarios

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
