# Exhibits: what produces each figure and table

*Generated from the `SPEC` block each script in `analyses/` declares. Do not edit by hand -- it is regenerated from the code, so it cannot drift.*

The paper's exhibits are produced in two steps. Each script in `analyses/` estimates one thing, by calling the shared estimator in `climatej2j/`, and saves the estimates to `outputs/estimates/<name>.json`. The scripts in `exhibits/` then draw the figures and fill the Extended Data tables from those files; their `assemble()` functions say which estimate goes where.

| Output | Drawn by | From |
|---|---|---|
| `outputs/Fig1.pdf`, `Fig2.pdf`, `EDFig1.pdf` (and `.png`) | `exhibits/figures.py` | cross_section, state_movers, metro_movers, after_tax, age_bands |
| `outputs/figure_data.json` (the plotted values) | `exhibits/figures.py` | the same |
| `outputs/Extended_Data.tex` (Extended Data Tables 1-8) | `exhibits/extended_data.py` | every analysis except age_bands and state_coverage |
| `outputs/paper_numbers.txt` (numbers quoted in the text) | `tools/paper_numbers.py` | state_movers, metro_movers, age_bands, sector_switchers, short_gaps, and the data directly |
| `outputs/state_coverage.txt` (the Methods' state-coverage check) | `analyses/state_coverage.py` | -- |

## Index

| Feeds | Analysis | Script |
|---|---|---|
| Fig. 1a; Fig. 2a (cross-state GDP); Extended Data Table 1 | U.S. state climate and GDP | `analyses/cross_section.py` |
| Fig. 1b; Figs. 2a-b; Extended Data Table 2, columns (1)-(3) | Earnings changes after moves between states | `analyses/state_movers.py` |
| Figs. 2a-b; Extended Data Table 2, columns (4)-(6); Extended Data Fig. 1 | Earnings changes after moves between metropolitan areas | `analyses/metro_movers.py` |
| Extended Data Table 3 | The gradient by heat- and cold-exposure measures | `analyses/heat_exposure.py` |
| Fig. 2b (net-of-tax rows); Extended Data Table 2 (net rows) | Earnings changes after moves, net of tax | `analyses/after_tax.py` |
| Fig. 2c | The temperature gradient by age band | `analyses/age_bands.py` |
| Extended Data Table 4 | The gradient on the trimmed sample | `analyses/trimming.py` |
| Extended Data Table 5 | The gradient excluding Alaska and Hawaii | `analyses/alaska_hawaii.py` |
| Extended Data Table 6 | Alternative standard-error clusterings | `analyses/clustering.py` |
| Extended Data Table 7 | Warmth as an amenity | `analyses/warmth_amenity.py` |
| Extended Data Table 8a | The gradient adding sector-switching movers | `analyses/sector_switchers.py` |
| Extended Data Table 8b | The gradient adding short-gap job moves | `analyses/short_gaps.py` |
| Methods (state coverage) | The gradient on the states LEHD observes in every year | `analyses/state_coverage.py` |

## The common specification

Most analyses share one estimator, defined once in `climatej2j/estimate.py` and `climatej2j/panels.py`. Where an analysis departs from it, the departure is stated in its entry below.

- **Unit of observation.** One cell per (origin, destination, destination NAICS sector, year); the metro tier replaces states with CBSAs.
- **Universe.** LEHD J2JOD End-to-End Stable flows -- the worker is employed for the full quarter at both the origin and the destination job, so there is no nonemployment gap.
- **Weighting.** Every regression is weighted by `EES`, the worker-migrant count, so coefficients describe the average mover rather than the average cell.
- **Units.** The temperature regressor is in degrees Celsius. The NOAA inputs are Fahrenheit and are converted in one place (`climatej2j/climate.py`); every reported coefficient is therefore per degree Celsius.
- **Controls.** The state controls (log population, population density, bachelor's share) are measured in the year of each move.
- **Inference.** Cluster-robust on the origin-destination pair, with the finite-sample correction (G/(G-1))((n-1)/(n-k)).

## Analyses

### U.S. state climate and GDP

**Feeds:** Fig. 1a; Fig. 2a (cross-state GDP); Extended Data Table 1. **Script:** `analyses/cross_section.py` → `outputs/estimates/cross_section.json`

| | |
|---|---|
| Sample | The 48 contiguous states, each variable averaged over 2015-2019. N = 48. |
| Outcome | Log real GDP per capita (BEA SAGDP1 real GDP over SEER population) |
| Regressor | Population-weighted mean annual state temperature, degrees Celsius |
| Controls | (2) log population, population density, bachelor's share (ACS 2015-2019); (3) adds the urban share (2010 Census) and the working-age (20-64) share |
| Fixed effects | None |
| Standard errors | HC1 |
| Weights | Unweighted |
| Equation | `log y_s = a + b * T_s + X_s' g + e_s` |
| Data inputs | `data/state_gdp.parquet`, `data/county_panel.parquet`, `data/state_area.parquet`, `data/state_education.parquet`, `data/state_urbanization.parquet`, `data/state_working_age.parquet` |

> Temperature enters as a LEVEL here, so the Fahrenheit-to-Celsius conversion subtracts 32 before dividing by 1.8.

### Earnings changes after moves between states

**Feeds:** Fig. 1b; Figs. 2a-b; Extended Data Table 2, columns (1)-(3). **Script:** `analyses/state_movers.py` → `outputs/estimates/state_movers.json`

| | |
|---|---|
| Sample | LEHD J2JOD End-to-End Stable interstate moves: the worker is employed for the full quarter at both the origin and destination job. One cell per (origin, destination, destination NAICS sector, year), 2000-2023. Same-sector moves only (origin sector = destination sector). All 50 states and DC. N = 688,219 cells. |
| Outcome | Within-worker change in mean quarterly earnings, log(avg_dest_earn) - log(avg_orig_earn) |
| Regressor | Destination-minus-origin population-weighted mean annual temperature, in DEGREES CELSIUS |
| Controls | (2) adds destination-minus-origin differences in log population, population density and bachelor's share, each measured in the year of the move; (3) adds origin and destination state fixed effects instead |
| Fixed effects | Year and destination (common) NAICS sector |
| Standard errors | Cluster-robust on the origin-destination state pair (2,550) |
| Weights | EES, the worker-migrant count in the cell |
| Equation | `dlog(earn)_{odst} = a + b * dT_{odt} + tau_t + sigma_s + e_{odst}` |
| Data inputs | `data/j2j_state_flows_samesector.parquet`, `data/state_avgtemp.parquet`, `data/county_panel.parquet`, `data/state_area.parquet`, `data/state_education_annual.parquet` |

> Fixed effects enter as explicit dummy columns, so R^2 is a total R^2. The binned scatter uses 25 equal-width bins of the temperature difference, each point the mover-weighted mean of both variables.

### Earnings changes after moves between metropolitan areas

**Feeds:** Figs. 2a-b; Extended Data Table 2, columns (4)-(6); Extended Data Fig. 1. **Script:** `analyses/metro_movers.py` → `outputs/estimates/metro_movers.json`

| | |
|---|---|
| Sample | LEHD J2JOD End-to-End Stable metro-to-metro moves: the worker is employed for the full quarter at both the origin and destination job. One cell per (origin, destination, destination NAICS sector, year), 2000-2023. CBSAs rather than states; same-sector moves only. Moves to or from LEHD's nonmetropolitan balance-of-state areas are excluded, since they have no metropolitan temperature. N = 5,100,136 cells. |
| Outcome | Within-worker change in mean quarterly earnings, log(avg_dest_earn) - log(avg_orig_earn) |
| Regressor | Destination-minus-origin population-weighted mean annual temperature, in DEGREES CELSIUS |
| Controls | (2) adds the state controls of the states the two CBSAs are assigned to (the first state in each CBSA's title), measured in the year of the move; (3) adds origin and destination CBSA fixed effects instead |
| Fixed effects | Year and destination (common) NAICS sector |
| Standard errors | Cluster-robust on the origin-destination CBSA pair (138,229) |
| Weights | EES, the worker-migrant count in the cell |
| Equation | `dlog(earn)_{odst} = a + b * dT_{odt} + tau_t + sigma_s + e_{odst}` |
| Data inputs | `data/j2j_metro_flows_samesector.parquet`, `data/metro_avgtemp.parquet`, `data/cbsa_county_crosswalk.parquet`, `data/county_panel.parquet`, `data/state_area.parquet`, `data/state_education_annual.parquet` |

> Fixed effects are absorbed by iterated weighted demeaning (the panel is ~5m rows), but R^2 is reported as a total R^2.

### The gradient by heat- and cold-exposure measures

**Feeds:** Extended Data Table 3. **Script:** `analyses/heat_exposure.py` → `outputs/estimates/heat_exposure.json`

| | |
|---|---|
| Sample | Same-sector state and metro moves within the contiguous states (Alaska and Hawaii excluded), 2000-2023, with every daily measure observed. N = 658,445 state cells and 4,890,217 metro cells. |
| Outcome | Within-worker change in mean quarterly earnings, log(avg_dest_earn) - log(avg_orig_earn) |
| Regressor | Destination-minus-origin mean temperature (C), cooling degree days, heating degree days (base 65 F) and days with Tmax > 30 C, each in turn |
| Controls | None |
| Fixed effects | Year and destination (common) NAICS sector |
| Standard errors | Cluster-robust on the origin-destination pair |
| Weights | EES, the worker-migrant count in the cell |
| Equation | `dlog(earn)_{odst} = a + b * dT_{odt} + tau_t + sigma_s + e_{odst}` |
| Data inputs | `data/j2j_state_flows_samesector.parquet`, `data/j2j_metro_flows_samesector.parquet`, `data/state_climate_daily.parquet`, `data/metro_climate_daily.parquet`, `data/cbsa_county_crosswalk.parquet` |

> Built from NOAA nClimGrid-Daily county area averages, not the monthly nClimDiv series used elsewhere. 'Per SD' multiplies each coefficient by the mover-weighted standard deviation of its own regressor.

### Earnings changes after moves, net of tax

**Feeds:** Fig. 2b (net-of-tax rows); Extended Data Table 2 (net rows). **Script:** `analyses/after_tax.py` → `outputs/estimates/after_tax.json`

| | |
|---|---|
| Sample | The same-sector state and metro samples of the main specification. |
| Outcome | Within-worker change in mean quarterly TAKE-HOME earnings, net of state income tax, or net of state and federal income tax and employee payroll tax |
| Regressor | Destination-minus-origin population-weighted mean annual temperature, in DEGREES CELSIUS |
| Controls | Columns (2) and (5) add the state control differences |
| Fixed effects | Year and destination (common) NAICS sector |
| Standard errors | Cluster-robust on the origin-destination pair |
| Weights | EES, the worker-migrant count in the cell |
| Equation | `dlog(earn)_{odst} = a + b * dT_{odt} + tau_t + sigma_s + e_{odst}` |
| Data inputs | `data/j2j_state_flows_samesector.parquet`, `data/j2j_metro_flows_samesector.parquet`, `data/state_avgtemp.parquet`, `data/metro_avgtemp.parquet`, `data/cbsa_county_crosswalk.parquet`, `data/county_panel.parquet`, `data/state_area.parquet`, `data/state_education_annual.parquet` |

> Net earnings were computed during panel construction from a TAXSIM schedule (1,281 income points per state and year, interpolated); no TAXSIM call is made here.

### The temperature gradient by age band

**Feeds:** Fig. 2c. **Script:** `analyses/age_bands.py` → `outputs/estimates/age_bands.json`

| | |
|---|---|
| Sample | LEHD age-band panels, estimated separately within each band A01-A08 and for A01-A07 pooled, 2000-2023. State: the sex-by-age J2JOD file, all movers (no sector detail). Metro: the same-sector age panel. |
| Outcome | Within-worker change in mean quarterly earnings, log(avg_dest_earn) - log(avg_orig_earn) |
| Regressor | Destination-minus-origin population-weighted mean annual temperature, in DEGREES CELSIUS |
| Controls | None |
| Fixed effects | State: year only. Metro: year and common sector. |
| Standard errors | Cluster-robust on the origin-destination pair |
| Weights | EES, the worker-migrant count in the cell |
| Equation | `dlog(earn)_{odst} = a + b * dT_{odt} + tau_t + sigma_s + e_{odst}` |
| Data inputs | `data/j2j_state_flows_annual_byage.parquet`, `data/j2j_metro_flows_age_samesector.parquet`, `data/state_avgtemp.parquet`, `data/metro_avgtemp.parquet` |

### The gradient on the trimmed sample

**Feeds:** Extended Data Table 4. **Script:** `analyses/trimming.py` → `outputs/estimates/trimming.json`

| | |
|---|---|
| Sample | The same-sector state and metro samples of the main specification, restricted to |temperature difference| <= 5, 10, 15 and 20 C; the last row applies no cap. |
| Outcome | Within-worker change in mean quarterly earnings, log(avg_dest_earn) - log(avg_orig_earn) |
| Regressor | Destination-minus-origin population-weighted mean annual temperature, in DEGREES CELSIUS |
| Controls | None |
| Fixed effects | Year and destination (common) NAICS sector |
| Standard errors | Cluster-robust on the origin-destination pair |
| Weights | EES, the worker-migrant count in the cell |
| Equation | `dlog(earn)_{odst} = a + b * dT_{odt} + tau_t + sigma_s + e_{odst}` |
| Data inputs | `data/j2j_state_flows_samesector.parquet`, `data/j2j_metro_flows_samesector.parquet`, `data/state_avgtemp.parquet`, `data/metro_avgtemp.parquet`, `data/cbsa_county_crosswalk.parquet` |

> '% kept' is the share of the full sample's movers (EES) that survives the cap.

### The gradient excluding Alaska and Hawaii

**Feeds:** Extended Data Table 5. **Script:** `analyses/alaska_hawaii.py` → `outputs/estimates/alaska_hawaii.json`

| | |
|---|---|
| Sample | The same-sector state and metro samples of the main specification; then dropping Alaska and Hawaii as destination, as origin, and on either side. |
| Outcome | Within-worker change in mean quarterly earnings, log(avg_dest_earn) - log(avg_orig_earn) |
| Regressor | Destination-minus-origin population-weighted mean annual temperature, in DEGREES CELSIUS |
| Controls | None |
| Fixed effects | Year and destination (common) NAICS sector |
| Standard errors | Cluster-robust on the origin-destination pair |
| Weights | EES, the worker-migrant count in the cell |
| Equation | `dlog(earn)_{odst} = a + b * dT_{odt} + tau_t + sigma_s + e_{odst}` |
| Data inputs | `data/j2j_state_flows_samesector.parquet`, `data/j2j_metro_flows_samesector.parquet`, `data/state_avgtemp.parquet`, `data/metro_avgtemp.parquet`, `data/cbsa_county_crosswalk.parquet` |

> Fixed effects are absorbed by demeaning, which gives coefficients identical to the dummy-variable regression.

### Alternative standard-error clusterings

**Feeds:** Extended Data Table 6. **Script:** `analyses/clustering.py` → `outputs/estimates/clustering.json`

| | |
|---|---|
| Sample | The same-sector state and metro samples of the main specification. |
| Outcome | Within-worker change in mean quarterly earnings, log(avg_dest_earn) - log(avg_orig_earn) |
| Regressor | Destination-minus-origin population-weighted mean annual temperature, in DEGREES CELSIUS |
| Controls | The second row of each block adds the state control differences |
| Fixed effects | Year and destination (common) NAICS sector |
| Standard errors | HC1; and clustered by OD pair, origin-year, destination-year, origin, destination, and three-way (pair, origin-year, destination-year) |
| Weights | EES, the worker-migrant count in the cell |
| Equation | `dlog(earn)_{odst} = a + b * dT_{odt} + tau_t + sigma_s + e_{odst}` |
| Data inputs | `data/j2j_state_flows_samesector.parquet`, `data/j2j_metro_flows_samesector.parquet`, `data/state_avgtemp.parquet`, `data/metro_avgtemp.parquet`, `data/cbsa_county_crosswalk.parquet`, `data/county_panel.parquet`, `data/state_area.parquet`, `data/state_education_annual.parquet` |

> Demeaning runs to 100 sweeps / 1e-10 here, tighter than the default.

### Warmth as an amenity

**Feeds:** Extended Data Table 7. **Script:** `analyses/warmth_amenity.py` → `outputs/estimates/warmth_amenity.json`

| | |
|---|---|
| Sample | LEHD all-industry metro-to-metro corridor totals (ind_level=A x A rows), 2000-2023. Column (1) is destination metro x year; columns (2)-(4) are directed corridor x year. |
| Outcome | Log migration flow -- total in-migration in column (1), the directed origin-to-destination flow in columns (2)-(4). NOT earnings. |
| Regressor | Destination's own mean temperature in column (1); destination-minus-origin temperature difference in columns (2)-(4) |
| Controls | Log destination population; column (3) adds log origin population |
| Fixed effects | Year throughout; metro-pair in (2)-(3); origin metro in (4) |
| Standard errors | Cluster-robust: destination CBSA in column (1), metro-pair otherwise |
| Weights | UNWEIGHTED -- each cell is one gravity unit |
| Data inputs | `data/j2j_metro_flows_corridor_totals.parquet`, `data/metro_avgtemp.parquet` |

> Column (1)'s temperature is F/1.8, a rescaling rather than a true Celsius level; see the module docstring. Significance stars come from t-statistic cutoffs, not p-values. The net-flow intercept's SE is clustered on the unordered metro pair.

### The gradient adding sector-switching movers

**Feeds:** Extended Data Table 8a. **Script:** `analyses/sector_switchers.py` → `outputs/estimates/sector_switchers.json`

| | |
|---|---|
| Sample | Three samples compared at each geographic level, ordered from most to least restricted: the same-sector panel with the common-sector fixed effect (the main samples), the all-mover panel with a destination-sector fixed effect, and the all-mover panel without a sector fixed effect. Columns (1)-(2) are states, columns (3)-(4) metropolitan areas. |
| Outcome | Within-worker change in mean quarterly earnings, log(avg_dest_earn) - log(avg_orig_earn) |
| Regressor | Destination-minus-origin population-weighted mean annual temperature, in DEGREES CELSIUS |
| Controls | Columns (2) and (4) add the state control differences; at the metro level these are state-level controls mapped to CBSAs through the county crosswalk |
| Fixed effects | Year throughout; destination or common sector as indicated by the row |
| Standard errors | Cluster-robust on the origin-destination pair -- state pair in columns (1)-(2), metro pair in columns (3)-(4) |
| Weights | EES, the worker-migrant count in the cell |
| Equation | `dlog(earn)_{odst} = a + b * dT_{odt} + tau_t + sigma_s + e_{odst}` |
| Data inputs | `data/j2j_state_flows_annual.parquet`, `data/j2j_state_flows_samesector.parquet`, `data/j2j_metro_flows_annual.parquet`, `data/j2j_metro_flows_samesector.parquet`, `data/state_avgtemp.parquet`, `data/metro_avgtemp.parquet`, `data/cbsa_county_crosswalk.parquet`, `data/county_panel.parquet`, `data/state_area.parquet`, `data/state_education_annual.parquet` |

> The state tier builds its fixed effects as explicit dummies and the metro tier absorbs them by demeaning, as in the main specifications.

### The gradient adding short-gap job moves

**Feeds:** Extended Data Table 8b. **Script:** `analyses/short_gaps.py` → `outputs/estimates/short_gaps.json`

| | |
|---|---|
| Sample | Row 1 is the same-sector End-to-End Stable state panel of the main specification. Rows 2 and 3 are the ALL-MOVER state panels: row 2 the End-to-End Stable universe, row 3 adding LEHD AQHire-S short-gap moves. Same-sector is not available for row 3 -- the AQHire-S panel carries no origin sector -- so the transition-definition contrast is rows 2 vs 3. |
| Outcome | Within-worker change in mean quarterly earnings, log(avg_dest_earn) - log(avg_orig_earn) |
| Regressor | Destination-minus-origin population-weighted mean annual temperature, in DEGREES CELSIUS |
| Controls | None |
| Fixed effects | Year and destination (common) NAICS sector |
| Standard errors | Cluster-robust on the origin-destination state pair |
| Weights | EES, the worker-migrant count in the cell |
| Equation | `dlog(earn)_{odst} = a + b * dT_{odt} + tau_t + sigma_s + e_{odst}` |
| Data inputs | `data/j2j_state_flows_samesector.parquet`, `data/j2j_state_flows_annual.parquet`, `data/j2j_state_flows_annual_allstable.parquet`, `data/state_avgtemp.parquet` |

> The AQHire-S panel weights on its own stable-flow count, normalised to EES in panels.load_state_panel.

### The gradient on the states LEHD observes in every year

**Feeds:** Methods (state coverage). **Script:** `analyses/state_coverage.py` → `outputs/estimates/state_coverage.json`

| | |
|---|---|
| Sample | Same-sector panels of the main specification, restricted four ways at state level (full; the states present in every year of 2000-2023; dropping AK, MA and MI; 2010-2015 only) and two at metro level (full; CBSAs assigned to the always-present states). Restrictions apply to origin and destination alike. |
| Outcome | Within-worker change in mean quarterly earnings, log(avg_dest_earn) - log(avg_orig_earn) |
| Regressor | Destination-minus-origin population-weighted mean annual temperature, in DEGREES CELSIUS |
| Controls | The second specification adds the state control differences; the third adds origin and destination fixed effects instead |
| Fixed effects | Year and destination (common) NAICS sector |
| Standard errors | Cluster-robust on the origin-destination pair |
| Weights | EES, the worker-migrant count in the cell |
| Equation | `dlog(earn)_{odst} = a + b * dT_{odt} + tau_t + sigma_s + e_{odst}` |
| Data inputs | `data/j2j_state_flows_samesector.parquet`, `data/j2j_metro_flows_samesector.parquet`, `data/state_avgtemp.parquet`, `data/metro_avgtemp.parquet`, `data/cbsa_county_crosswalk.parquet`, `data/county_panel.parquet`, `data/state_area.parquet`, `data/state_education_annual.parquet` |

> The always-present set is computed from the data rather than listed, so it follows the LEHD release.
