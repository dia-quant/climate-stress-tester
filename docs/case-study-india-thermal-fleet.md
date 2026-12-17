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
streamlit run app/streamlit_app.py               # the fleet is the dashboard's default portfolio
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
| Baseline | today | 0.10% | – | 0.05% – 0.12% |
| SSP2-4.5 | 2030 | 0.11% | 0.11% – 0.12% | 0.05% – 0.14% |
| SSP2-4.5 | 2050 | 0.15% | 0.11% – 0.20% | 0.06% – 0.21% |
| SSP2-4.5 | 2080 | 0.23% | 0.16% – 0.38% | 0.09% – 0.41% |
| SSP5-8.5 | 2050 | 0.17% | 0.10% – 0.25% | 0.06% – 0.27% |
| SSP5-8.5 | 2080 | 0.28% | 0.16% – 0.58% | 0.09% – 0.60% |

By 2080 under SSP5-8.5, expected annual flood loss on the fleet is about **USD 720 m a year**
(central estimate), against about USD 270 m today.

The "main driver" column below is the hazard that dominates each plant's 2080 EAL in the model output.

- **Flood risk is concentrated.** Only 27 of 168 plants show any loss, and **10 plants carry 81% of
  the 2080 EAL**. For a lender this is a name-concentration question, not a portfolio-wide one.
- **Coastal risk grows fastest.** Coastal flooding rises from 0.012% to 0.105% of value by 2080 (×9)
  as sea levels rise, while riverine flooding rises from 0.093% to 0.172%.
- **Risk rises steadily from today.** Riverine projections are bias-corrected against today's
  observed-weather baseline. Compared raw, the climate models start out drier than observed here,
  and riverine loss appeared to fall by 2030 (0.093% to 0.055–0.061%). That was model bias, not a
  forecast of falling risk.
- **The tail is much larger than the mean.** If each exposed plant were hit by its own 1-in-100 year
  flood, losses would sum to 7.0% of portfolio value in 2080. 23 plants have a non-zero 1-in-100
  year loss, and 20 of them would lose more than 10% of their value in that event.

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
| Budge Budge | Coal | 750 | 1.7% | 10.4% | 8.6 – 13.7% | Coastal (Hooghly estuary) |
| Barh STPP II | Coal | 1,320 | 1.9% | 6.2% | 1.9 – 16.3% | Riverine (Ganges) |
| Uran GT | Gas | 672 | 0.4% | 18.0% | 13.6 – 22.9% | Coastal (Navi Mumbai) |
| Simhadri | Coal | 2,000 | 0.7% | 2.8% | 0.9 – 4.2% | Riverine (near Visakhapatnam) |
| Mundra UMPP | Coal | 4,000 | 0.0% | 0.9% | 0.8 – 1.2% | Coastal (Gulf of Kutch) |
| Dahanu | Coal | 500 | 1.6% | 6.2% | 2.7 – 9.2% | Riverine (coastal Maharashtra site) |
| Ukai | Coal | 1,110 | 1.8% | 2.9% | 0.8 – 9.0% | Riverine (Tapi) |
| Haldia | Coal | 600 | 1.7% | 4.4% | 3.6 – 5.8% | Coastal (Hooghly estuary) |

Four plants (Uran, Budge Budge, Barh II, Dahanu) exceed the 5%-a-year review threshold and are
flagged. They are the first candidates for a site visit or a high-resolution flood study. The wide
climate range at Barh (1.9–16.3%) shows that the climate models disagree strongly about the Ganges.

## What the five methodology fixes changed

| Variant | EAL today | EAL SSP5-8.5 2080 |
|---|---|---|
| **Current method** (defence heights fixed) | 0.10% | **0.28%** |
| Defence return periods fixed (previous method) | 0.10% | 0.14% |
| FLOPROS maximum protection | 0.06% | 0.17% |
| No flood defences | 0.83% | 1.50% |

- **Defence heights fixed:** holding the defence return period constant, as the previous version
  did, would have reported little climate change for this fleet (0.10% → 0.14%). The climate
  signal is about four times larger once defences are allowed to be overtopped more often as
  floods worsen.
- **Defence data is the dominant assumption.** With no defences, losses are eight times higher, so
  site-level defence data is worth more than any other refinement.

## Credit view (all hazards)

The sections above cover flood. The credit view adds cyclone wind damage and plant downtime from
flood, hot air and drought, then translates the annual climate cost into loan metrics. Each plant is
treated as the collateral for one loan made today, sized to the lower of 60% LTV and a 1.5× DSCR and
repaid with level payments over 20 years, so the book (USD 149bn across 164 loans) is repaid by 2045.
The 4 flagged plants are excluded from totals.

| Physical climate | Today | SSP5-8.5, 2050 | SSP5-8.5, 2080 |
|---|---|---|---|
| Expected annual loss, all hazards (% of value) | 0.18% | 0.24% | 0.29% |
| of which cyclone wind | 0.10% | 0.13% | 0.13% |
| Physical climate cost a year (damage + downtime) | USD 556M | USD 757M | USD 1,016M |

| Lifetime of today's loans, SSP5-8.5 physical | Lifetime expected loss | Chance a loan defaults before repayment | Central NGFS run |
|---|---|---|---|
| Today's climate, no transition (reference) | 215 bps | 26% | – |
| Physical climate change only | 218 bps | 27% | – |
| NGFS Current Policies | 247 bps | 31% | MESSAGEix-GLOBIOM |
| NGFS Fragmented World | 1,087 bps | 93% | MESSAGEix-GLOBIOM |
| NGFS NDCs | 1,128 bps | 92% | GCAM |
| NGFS Delayed Transition | 1,536 bps | 94% | MESSAGEix-GLOBIOM |
| NGFS Below 2 °C | 3,317 bps | 94% | MESSAGEix-GLOBIOM |
| NGFS Net Zero 2050 | 3,583 bps | 94% | GCAM |

Default probabilities are Moody's long-run one-year default rates for each rating (1983–2006), and
recovery is calibrated to Moody's 79.5% average recovery on project finance bank loans; the central
NGFS run is, for each scenario, the model giving the median lifetime loss at these settings.

- **Wind is the largest single hazard for this fleet today**, driven by east-coast plants. It is
  larger than river and coastal flooding combined (0.10% against 0.08% of value).
- **Physical climate change barely reaches today's loans.** Physical cost grows most after 2050, and
  these loans are repaid by 2045: physical change adds only about 3 bps of lifetime loss (215 → 218).
  It matters for new lending and for the assets' value, not for this book.
- **Event-year coverage is the binding physical constraint.** About a quarter of loans would breach
  1.0× DSCR in a 1-in-100 year event year even today, because the plants are assumed to sit at
  ground level behind the same default 50-year defences, with no insurance.
- **Under Current Policies, transition is a slow squeeze.** NGFS keeps India's coal running and the
  carbon price stays small (about USD 4–6/t to 2050, 2024 dollars); with 75% passed through to
  tariffs, lifetime loss rises from 215 to 247 bps.
- **Under NDCs, the carbon price alone does the damage.** In the central run (GCAM) India's coal keeps
  running at today's output, but the price reaches about USD 38/t by 2035 and USD 41/t by 2040. With a
  quarter of it unrecovered, that takes about half of a coal plant's EBITDA, most loans fall to the
  bottom climate-adjusted rating in the 2030s, and lifetime loss reaches 1,128 bps.
- **Timing matters as much as severity.** Fragmented World and Delayed Transition phase coal out by
  2050, but late: in their central run (MESSAGEix-GLOBIOM) coal still runs at full output in 2030 and
  falls to about 50–60% by 2040, when much of each loan is already repaid. Fragmented World therefore
  costs slightly less over the loans' life (1,087 bps) than NDCs, whose price bites earlier; Delayed
  Transition's steeper price (about USD 106/t by 2040) takes it to 1,536 bps. Below 2 °C and Net Zero 2050
  hit from 2030: a USD 73/t price with coal at three quarters of today's output retires 34 plants by
  2030 under Below 2 °C, and USD 146/t with coal at under half retires 144 under Net Zero 2050. Lifetime
  loss is over 3,300 bps.
- **Pass-through decides most of it.** With the NDC run held fixed, 100% pass-through removes all
  transition loss (back to 218 bps) and 0% raises it to about 3,200 bps (the Credit tab's sensitivity
  table). Pass-through cannot protect against lost output, so the phase-out scenarios stay severe even
  at 100%.
- **Read the stranded results as direction, not precision.** Plants close by age only (efficiency,
  contracts and grid needs also matter), defaults are independent across loans, and the view is a
  run-off of today's book with no refinancing or new lending.

Loan terms, tariffs, margins and the DSCR thresholds of the master scale are illustrative (see the
README). These figures show how the pieces connect, not a credit opinion on any plant.

## Data quality findings

1. **FLOPROS has no site-specific information for India.** It assigns all 167 covered plants the same
   50-year standard for both riverine and coastal flooding. In practice the "default protection" is a
   single national assumption, so lender-supplied `flood_protection_rp` values would change the
   result materially.
2. **Some plants fall on water pixels.** 12 plants sit on cells the riverine model marks as
   permanent water. Eleven are on the coast or estuaries (including Trombay, Tarapur, Tuticorin, Vizag and both
   Kudankulam records), and Kota sits on the Chambal river. One Kudankulam record also falls offshore
   in the coastal grid. These plants are treated as dry for that hazard and reported as warnings. For
   coastal plants that is mostly harmless, because riverine flooding is not their main risk, but
   Kota's riverine exposure is effectively unassessed. A production version would snap these to the
   nearest land cell, or use site footprints.
3. **No damage curve exists for power plants.** The JRC industrial curve is a proxy. Turbine halls,
   switchyards and coal yards fail at different depths, and a plant that loses its switchyard loses
   generation long before its structure is "damaged".

## What a credit analyst would do next

- Load real loan data (`loan_amount`, tenor, rate) and plant earnings (`annual_ebitda` or tariff
  and capacity factor) in place of the defaults, and swap in the institution's master scale.
- Collect defence standards, plinth heights and cooling technology for the exposed plants. Most of
  the physical uncertainty sits there.
- Set carbon pass-through per PPA, and check each NGFS model as well as the median (NGFS Model
  selector): under Current Policies they disagree on whether Indian coal keeps running.
- Load real loan start dates and tenors (`loan_start_year`, `loan_tenor_years`): lifetime loss hinges
  on how much of each loan is left when the transition bites.
- Rank closures by efficiency and contract as well as age, and add rainfall-driven flooding: the
  largest gaps left for this fleet.

## Data credits

WRI Global Power Plant Database v1.3.0 (Global Energy Observatory, Google, KTH Royal Institute of
Technology, Enipedia, World Resources Institute; CC BY 4.0). Hazard and damage sources as listed in
the [README](../README.md#data-sources-and-credits).
