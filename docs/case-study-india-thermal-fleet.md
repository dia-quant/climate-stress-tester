# Case study: India's thermal power fleet

This case study applies the stress tester to a real portfolio: every Indian coal, gas and nuclear
plant of at least 500 MW in the WRI Global Power Plant Database. That is 168 plants and 214 GW, or
roughly the large-plant book of a lender to the Indian power sector. Thermal plants are sited on
rivers and coasts for cooling water, so they are a natural test of a flood model.

> **Read this as a demonstration of the method, not an assessment of any plant or operator.**
> Every number below is an output of open, ~1 km screening data with the assumptions stated here.
> Plant-level results need site data (elevation, defences, layout) before anyone relies on them.

Reproduce:

```bash
python scripts/build_power_portfolio.py india_thermal_power_fleet   # downloads GPPD, writes the CSV
stresstest data/portfolios/india_thermal_power_fleet.csv --out india_results.csv
streamlit run app/streamlit_app.py               # then pick India Thermal Power Fleet in the sidebar
```

## Portfolio and assumptions

| Item | Value |
|---|---|
| Plants | 147 coal (192 GW), 16 gas (15 GW), 5 nuclear (7 GW) |
| Locations | GPPD coordinates (WRI geolocation), used as given |
| Value | Replacement-cost estimate: capacity × assumed capital cost of USD 1,200 / 700 / 2,800 per kW (coal / gas / nuclear); USD 261 bn in total |
| Damage curve | JRC industrial buildings, Asia (no power-plant-specific curve is used) |
| Damageable share | 100% of value (`structure_share` = 1) |
| Flood defences | FLOPROS minimum, defence heights held fixed under future climate |
| Riverine baseline | Climate-model changes applied to today's observed-weather baseline (delta method, see the README) |
| Hazards | Flood sections: riverine and coastal flood. Credit view adds cyclone wind and plant downtime from flood, hot air and drought. Heat: work hours lost, cooling demand. No rainfall-driven flooding |
| Heat | Medium work intensity (industrial default), 6 CMIP6 models, each compared with its own historical run |

The capital costs are round-number assumptions for illustration. They set the weighting between
fuels but do not change percentage results within a fuel type.

## Headline results

Portfolio flood expected annual loss (EAL), % of total value:

| Scenario | Horizon | EAL | Climate range | All-source range |
|---|---|---|---|---|
| Baseline | today | 0.14% | – | 0.06% – 0.17% |
| SSP2-4.5 | 2030 | 0.14% | 0.14% – 0.16% | 0.07% – 0.19% |
| SSP2-4.5 | 2050 | 0.19% | 0.13% – 0.24% | 0.07% – 0.27% |
| SSP2-4.5 | 2080 | 0.28% | 0.18% – 0.50% | 0.10% – 0.52% |
| SSP5-8.5 | 2050 | 0.23% | 0.13% – 0.36% | 0.07% – 0.38% |
| SSP5-8.5 | 2080 | 0.40% | 0.22% – 0.79% | 0.12% – 0.82% |

By 2080 under SSP5-8.5, expected annual flood loss on the fleet is about **USD 1.0 bn a year**
(central estimate), against about USD 360 m today.

The "main driver" column below is the hazard that dominates each plant's 2080 EAL in the model output.

- **Flood risk is concentrated.** Only 33 of 168 plants show any loss, and **10 plants carry 78% of
  the 2080 EAL**. For a lender this is a name-concentration question, not a portfolio-wide one.
- **Coastal risk grows fastest.** Coastal flooding rises from 0.012% to 0.105% of value by 2080 (×9)
  as sea levels rise, while riverine flooding rises from 0.125% to 0.295%.
- **Risk rises steadily from today.** Riverine projections are bias-corrected against today's
  observed-weather baseline. Compared raw, the climate models start out drier than observed here,
  and riverine loss appeared to fall by 2030. That was model bias, not a forecast of falling risk.
- **The tail is much larger than the mean.** If each exposed plant were hit by its own 1-in-100 year
  flood, losses would sum to 8.9% of portfolio value in 2080. 29 plants have a non-zero 1-in-100
  year loss, and 24 of them would lose more than 10% of their value in that event.

## Heat

Heat does not damage plants the way floods do, but it raises operating costs across the whole
fleet, whereas flood loss is concentrated in two dozen plants.

| Scenario | Horizon | Change in work hours lost | Change in cooling demand |
|---|---|---|---|
| SSP2-4.5 | 2050 | +7.2 pp (5.2 to 10.0) | +13.7% (9.3 to 19.9) |
| SSP5-8.5 | 2050 | +9.5 pp (6.9 to 11.7) | +20.8% (13.2 to 27.6) |
| SSP5-8.5 | 2080 | n/a (data to 2050) | +44.6% (36.1 to 53.0) |

Ranges are across climate models. Work hours lost is value-weighted over the fleet; cooling demand is the change in value-weighted degree days. Today the indicator puts work
hours lost at about 29%. It assumes un-cooled conditions, so read it as a measure of outdoor and
plant-floor exposure, not of control rooms. The bigger heat risk for a thermal plant, lower output
and cooling-water limits in hot spells, enters the credit view below as downtime.

## Most exposed plants (SSP5-8.5, 2080)

| Plant | Fuel | MW | EAL today | EAL 2080 | Climate range | Main driver |
|---|---|---|---|---|---|---|
| Tarapur | Nuclear | 1,400 | 1.6% | 5.7% | 2.6 – 8.4% | Riverine (coastal Maharashtra site, read 0.9 km inland) |
| Barh STPP II | Coal | 1,320 | 1.9% | 6.2% | 1.9 – 16.3% | Riverine (Ganges) |
| Budge Budge | Coal | 750 | 1.7% | 10.4% | 8.6 – 13.7% | Coastal (Hooghly estuary) |
| Uran GT | Gas | 672 | 0.4% | 18.0% | 13.6 – 22.9% | Coastal (Navi Mumbai) |
| Rihand | Coal | 3,000 | 2.0% | 2.0% | 2.0 – 2.0% | Riverine (Rihand reservoir) |
| Simhadri | Coal | 2,000 | 0.7% | 2.8% | 0.9 – 4.2% | Riverine (near Visakhapatnam) |
| Trombay | Coal | 750 | 1.4% | 6.1% | 2.7 – 14.1% | Riverine (Mumbai harbour, read 0.9 km inland) |
| Mundra UMPP | Coal | 4,000 | 0.0% | 0.9% | 0.8 – 1.2% | Coastal (Gulf of Kutch) |
| Ukai | Coal | 1,110 | 1.8% | 2.9% | 0.8 – 9.0% | Riverine (Tapi) |
| Dahanu | Coal | 500 | 1.6% | 6.2% | 2.7 – 9.2% | Riverine (coastal Maharashtra site) |

Ranked by expected annual loss in US dollars in 2080. Six plants (Uran, Budge Budge, Barh II, Dahanu,
Tarapur and Trombay) exceed the 5%-a-year review threshold and are flagged. They are the first
candidates for a site visit or a high-resolution flood study. Tarapur and Trombay were dry before
shoreline snapping (their own cells are water in the riverine map); read from the nearest land cell
they show material loss, which is why they now need review. The wide climate range at Barh
(1.9–16.3%) shows that the climate models disagree strongly about the Ganges.

## What the five methodology fixes changed

| Variant | EAL today | EAL SSP5-8.5 2080 |
|---|---|---|
| **Current method** (defence heights fixed) | 0.14% | **0.40%** |
| Defence return periods fixed (previous method) | 0.14% | 0.18% |
| FLOPROS maximum protection | 0.07% | 0.26% |
| No flood defences | 1.09% | 1.95% |

- **Defence heights fixed:** holding the defence return period constant, as the previous version
  did, would have reported little climate change for this fleet (0.14% → 0.18%). The climate
  signal is almost six times larger once defences are allowed to be overtopped more often as
  floods worsen.
- **Defence data is the dominant assumption.** With no defences, losses are eight times higher, so
  site-level defence data is worth more than any other refinement.

## Credit view (all hazards)

The sections above cover flood. The credit view adds cyclone wind damage and plant downtime from
flood, hot air and drought, then translates the annual climate cost into loan metrics. Each plant is
treated as the collateral for one loan made today, sized to the lower of 60% LTV and a 1.5× DSCR and
repaid with level payments over 20 years, so the book (USD 147bn across 162 loans) is repaid by 2045.
The 6 flagged plants are excluded from totals.

| Physical climate | Today | SSP5-8.5, 2050 | SSP5-8.5, 2080 |
|---|---|---|---|
| Expected annual loss, all hazards (% of value) | 0.18% | 0.24% | 0.30% |
| of which cyclone wind | 0.10% | 0.12% | 0.12% |
| Physical climate cost a year (damage + downtime) | USD 552M | USD 761M | USD 1,043M |

| Lifetime of today's loans, SSP5-8.5 physical | Lifetime expected loss | Chance a loan defaults before repayment | Central NGFS run |
|---|---|---|---|
| Today's climate, no transition (reference) | 219 bps | 27% | – |
| Physical climate change only | 222 bps | 27% | – |
| NGFS Current Policies | 255 bps | 32% | MESSAGEix-GLOBIOM |
| NGFS Fragmented World | 1,158 bps | 94% | MESSAGEix-GLOBIOM |
| NGFS NDCs | 1,208 bps | 94% | GCAM |
| NGFS Delayed Transition | 1,625 bps | 95% | MESSAGEix-GLOBIOM |
| NGFS Below 2 °C | 3,465 bps | 95% | MESSAGEix-GLOBIOM |
| NGFS Low Demand | 3,628 bps | 95% | MESSAGEix-GLOBIOM |
| NGFS Net Zero 2050 | 3,640 bps | 95% | GCAM |

Default probabilities are Moody's long-run one-year default rates for each rating (1983–2006), and
recovery is calibrated to Moody's 79.5% average recovery on project finance bank loans; the central
NGFS run is, for each scenario, the model giving the median lifetime loss at these settings. Carbon
pass-through blends 80% on output sold under long-term contracts with 30% on open-market sales, with
87% sold under contracts (CERC's 2024-25 short-term market share is 13%): about 74% overall.

- **Wind is the largest single hazard for this fleet today**, driven by east-coast plants. It is
  larger than river and coastal flooding combined (0.10% against 0.09% of value).
- **Physical climate change barely reaches today's loans.** Physical cost grows most after 2050, and
  these loans are repaid by 2045: physical change adds only about 3 bps of lifetime loss (219 → 222).
  It matters for new lending and for the assets' value, not for this book.
- **Event-year coverage is the binding physical constraint.** About a fifth of loans (36 of 162) would breach
  1.0× DSCR in a 1-in-100 year event year even today, because the plants are assumed to sit at
  ground level behind the same default 50-year defences, with no insurance.
- **Under Current Policies, transition is a slow squeeze.** NGFS keeps India's coal running and the
  carbon price stays small (about USD 4–6/t to 2050, 2024 dollars); with about three quarters passed
  through to tariffs, lifetime loss rises from 219 to 255 bps.
- **Under NDCs, the carbon price alone does the damage.** In the central run (GCAM) India's coal keeps
  running at today's output, but the price reaches about USD 38/t by 2035 and USD 41/t by 2040. With a
  quarter of it unrecovered, that takes about half of a coal plant's EBITDA, most loans fall to the
  bottom climate-adjusted rating in the 2030s, and lifetime loss reaches 1,208 bps.
- **Timing matters as much as severity.** Fragmented World and Delayed Transition phase coal out by
  2050, but late: in their central run (MESSAGEix-GLOBIOM) coal still runs at full output in 2030 and
  falls to about 50–60% by 2040, when much of each loan is already repaid. Fragmented World therefore
  costs slightly less over the loans' life (1,158 bps) than NDCs, whose price bites earlier; Delayed
  Transition's steeper price (about USD 106/t by 2040) takes it to 1,625 bps. Below 2 °C and Net Zero 2050
  hit from 2030: a USD 73/t price with coal at three quarters of today's output retires 35 plants by
  2030 under Below 2 °C, and USD 146/t with coal at under half retires 143 under Net Zero 2050. Lifetime
  loss is over 3,400 bps.
- **Pass-through decides most of it.** With the NDC run held fixed, full pass-through removes all
  transition loss (back to 222 bps) and none raises it to about 3,240 bps. Contracts are the lever:
  if every plant sold on long-term contracts the NDC loss would be 872 bps; if every plant sold on the
  open market, 2,632 bps (the Credit tab's sensitivity table). Pass-through cannot protect against
  lost output, so the phase-out scenarios stay severe even at 100%.
- **Read the stranded results as direction, not precision.** Plants close by age only (efficiency,
  contracts and grid needs also matter), defaults are independent across loans, and the default view is
  a run-off of today's book.
- **A book that stays lent feels more of it.** If each loan were refinanced at maturity instead of
  repaid (the Credit tab's constant-book option, to 2080, defaulted loans not replaced), physical
  climate change after 2045 starts to count: loss rises from 370 bps in today's climate to 384 bps,
  and to 504 bps under Current Policies and 2,105 bps under NDCs.

Loan terms, tariffs, margins and the DSCR thresholds of the master scale are illustrative (see the
README). These figures show how the pieces connect, not a credit opinion on any plant.

## Data quality findings

1. **FLOPROS has no site-specific information for India.** It assigns all 167 covered plants the same
   50-year standard for both riverine and coastal flooding. In practice the "default protection" is a
   single national assumption, so lender-supplied `flood_protection_rp` values would change the
   result materially.
2. **Some plants fall on water pixels.** 12 plants sit on cells the riverine model marks as
   permanent water, mostly on the coast or estuaries (Trombay, Tarapur, Tuticorin, Vizag, Haldia and
   both Kudankulam records), and Kota on the Chambal river. The model reads these from the nearest
   land cell within five cells (about 4.6 km); 11 snap 0.8–2.0 km and are listed as warnings. This
   matters: Tarapur and Trombay go from dry to above the review threshold, and Kota, previously
   unassessed, shows no riverine loss behind its 50-year defence. One Kudankulam record has no land
   cell nearby in either flood map and stays dry. Site footprints would do better than a single
   point.
3. **No damage curve exists for power plants.** The JRC industrial curve is a proxy. Turbine halls,
   switchyards and coal yards fail at different depths, and a plant that loses its switchyard loses
   generation long before its structure is "damaged".

## What a credit analyst would do next

- Load real loan data (`loan_amount`, tenor, rate) and plant earnings (`annual_ebitda` or tariff
  and capacity factor) in place of the defaults, and swap in the institution's master scale.
- Collect defence standards, plinth heights and cooling technology for the exposed plants. Most of
  the physical uncertainty sits there.
- Set each plant's contracted share (`contracted_share`) from its PPAs, and check each NGFS model as well as the median (NGFS Model
  selector): under Current Policies they disagree on whether Indian coal keeps running.
- Load real loan start dates and tenors (`loan_start_year`, `loan_tenor_years`): lifetime loss hinges
  on how much of each loan is left when the transition bites.
- Rank closures by efficiency and contract as well as age, and add rainfall-driven flooding: the
  largest gaps left for this fleet.

## Data credits

WRI Global Power Plant Database v1.3.0 (Global Energy Observatory, Google, KTH Royal Institute of
Technology, Enipedia, World Resources Institute; CC BY 4.0). Hazard and damage sources as listed in
the [README](../README.md#data-sources-and-credits).
