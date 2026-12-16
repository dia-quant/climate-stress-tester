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
python scripts/build_india_power_portfolio.py   # downloads GPPD, writes data/portfolios/india_thermal_fleet.csv
stresstest data/portfolios/india_thermal_fleet.csv --out india_results.csv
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
| Hazards | Riverine and coastal flood; heat (work hours lost, cooling demand). No rainfall-driven flooding, cyclone wind or water stress |
| Heat | Medium work intensity (industrial default), 6 CMIP6 models, each compared with its own historical run |

The capital costs are round-number assumptions for illustration. They set the weighting between
fuels but do not change percentage results within a fuel type.

## Headline results

Portfolio flood expected annual loss (EAL), % of total value:

| Scenario | Horizon | EAL | Climate range | All-source range |
|---|---|---|---|---|
| Baseline | today | 0.10% | – | 0.05% – 0.12% |
| SSP2-4.5 | 2050 | 0.12% | 0.07% – 0.29% | 0.04% – 0.30% |
| SSP2-4.5 | 2080 | 0.21% | 0.13% – 0.50% | 0.07% – 0.50% |
| SSP5-8.5 | 2050 | 0.13% | 0.07% – 0.27% | 0.04% – 0.28% |
| SSP5-8.5 | 2080 | 0.25% | 0.13% – 0.69% | 0.07% – 0.70% |

By 2080 under SSP5-8.5, expected annual flood loss on the fleet is about **USD 650 m a year**
(central estimate), against about USD 270 m today.

The "main driver" column below is the hazard that dominates each plant's 2080 EAL in the model output.

- **Flood risk is concentrated.** Only 24 of 168 plants show any loss, and **10 plants carry 85% of
  the 2080 EAL**. For a lender this is a name-concentration question, not a portfolio-wide one.
- **Coastal risk grows fastest.** Coastal flooding rises from 0.012% to 0.105% of value by 2080 (×9)
  as sea levels rise, while riverine flooding rises from 0.093% to 0.143%.
- **2030 sits below today.** This is the known baseline inconsistency (riverine baseline from
  observed weather, projections from climate models), not a forecast of falling risk.
- **The tail is much larger than the mean.** If each exposed plant were hit by its own 1-in-100 year
  flood, losses would sum to 5.1% of portfolio value in 2080. 21 plants have a non-zero 1-in-100
  year loss, and 18 of them would lose more than 10% of their value in that event.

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
and cooling-water limits in hot spells, is not modelled yet.

## Most exposed plants (SSP5-8.5, 2080)

| Plant | Fuel | MW | EAL today | EAL 2080 | Climate range | Main driver |
|---|---|---|---|---|---|---|
| Budge Budge | Coal | 750 | 1.7% | 10.4% | 8.6 – 13.7% | Coastal (Hooghly estuary) |
| Barh STPP II | Coal | 1,320 | 1.9% | 5.9% | 1.9 – 17.6% | Riverine (Ganges) |
| Uran GT | Gas | 672 | 0.4% | 18.2% | 13.6 – 22.9% | Coastal (Navi Mumbai) |
| Simhadri | Coal | 2,000 | 0.7% | 3.1% | 0.8 – 4.3% | Riverine (near Visakhapatnam) |
| Mundra UMPP | Coal | 4,000 | 0.0% | 0.9% | 0.8 – 1.2% | Coastal (Gulf of Kutch) |
| Dahanu | Coal | 500 | 1.6% | 7.3% | 3.3 – 11.6% | Riverine (coastal Maharashtra site) |
| Ukai | Coal | 1,110 | 1.8% | 3.3% | 1.0 – 7.0% | Riverine (Tapi) |
| Haldia | Coal | 600 | 1.7% | 4.4% | 3.6 – 5.8% | Coastal (Hooghly estuary) |

Four plants (Uran, Budge Budge, Barh II, Dahanu) exceed the 5%-a-year review threshold and are
flagged. They are the first candidates for a site visit or a high-resolution flood study. The wide
climate range at Barh (1.9–17.6%) shows that the climate models disagree strongly about the Ganges.

## What the five methodology fixes changed

| Variant | EAL today | EAL SSP5-8.5 2080 |
|---|---|---|
| **Current method** (defence heights fixed) | 0.10% | **0.25%** |
| Defence return periods fixed (previous method) | 0.10% | 0.11% |
| FLOPROS maximum protection | 0.06% | 0.16% |
| No flood defences | 0.83% | 1.50% |

- **Defence heights fixed:** holding the defence return period constant, as the previous version
  did, would have reported almost no climate change for this fleet (0.10% → 0.11%). The climate
  signal is two to three times larger once defences are allowed to be overtopped more often as
  floods worsen.
- **Defence data is the dominant assumption.** With no defences, losses are eight times higher, so
  site-level defence data is worth more than any other refinement.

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

- Replace the replacement-cost proxy with exposure at default or the collateral value per plant, and
  set `structure_share` accordingly.
- Collect defence standards and plinth heights for the 24 exposed plants. Most of the uncertainty
  sits there.
- Add business-interruption loss (lost generation × tariff), which for a power plant likely exceeds
  physical damage.
- Add the hazards that matter most in India: rainfall-driven flooding, cyclone wind on the east coast,
  and heat and water stress for cooling water availability.

## Data credits

WRI Global Power Plant Database v1.3.0 (Global Energy Observatory, Google, KTH Royal Institute of
Technology, Enipedia, World Resources Institute; CC BY 4.0). Hazard and damage sources as listed in
the [README](../README.md#data-sources-and-credits).
