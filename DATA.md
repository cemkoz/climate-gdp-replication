# Data

Every file in `data/` is zstd parquet, read through `climatej2j/io.py`. Nothing here is
downloaded at run time.

## Sources

| Source | Provider | What it gives the paper |
|---|---|---|
| **J2JOD, state** (`d_f_gs_ns_oslp_u`, 51 files) | Census LEHD | Origin–destination–sector–year flow cells with worker counts and mean quarterly earnings at both jobs. The core dataset. |
| **J2JOD, metropolitan** (`sarhe_f_gb_ns_oslp_u`, 435 files: 386 CBSAs + 49 `XX999` state-remainder codes) | Census LEHD | The same at CBSA level, plus the age-band decomposition used for Fig. 2c. |
| **nClimDiv, monthly** | NOAA | County monthly mean temperature, 1895–2023. The paper's climate series, and the default. |
| **nClimGrid-Daily** | NOAA NCEI | County daily mean/max/min, 1991–2024 → annual means, degree days and threshold-day counts. CONUS only. Used only by the heat-exposure analysis (Extended Data Table 3), which needs daily exposure measures. |
| **County population** | NCI SEER | Population weights for aggregating county temperature to states and CBSAs, and the working-age share. Harmonised to constant county definitions, which matters across Connecticut's 2022 county→planning-region change. |
| **SAGDP1** | BEA | State real GDP per capita for the cross-section (Fig. 1a, Extended Data Table 1). |
| **ACS PUMS** (IPUMS) | IPUMS USA | The state bachelor's share (25+): by year for the mover controls, and pooled over 2015–2019 for the cross-section. |
| **CBSA delineation** (`list1_2020` + `list1_2023`) | Census | CBSA ↔ county crosswalk, built as a vintage union: 2020 is the base (legacy counties nationwide), plus CBSA codes that exist only in 2023, which LEHD uses for recoded metros. |
| **State area** | Census | Land area, for population density. |
| **Urbanisation** | Census 2010 | Urban share, a cross-section control (Extended Data Table 1). |
| **TAXSIM 35** | NBER | State + federal liability schedule for the take-home earnings (Fig. 2b, Extended Data Table 2). |

## Data availability

Every source is public. None requires a restricted-access agreement, a research data centre,
or a licence fee; one (IPUMS) requires a free account. The J2J data used here are the
*public-use* Job-to-Job Origin-Destination Statistics, not LEHD restricted microdata.

| Source | Where to get it | Vintage used | Terms |
|---|---|---|---|
| J2JOD, state and metropolitan | <https://lehd.ces.census.gov/data/> → J2J → Origin-Destination | **Release R2026Q1** (state files downloaded 2026-04-24, metro 2026-04-30 to 05-05; byte-identical to `data/j2j/R2026Q1/` on the LEHD archive). Data through 2024Q4; the analysis window ends 2023 | Public domain (U.S. Government work) |
| nClimDiv, county monthly | <https://www.ncei.noaa.gov/pub/data/cirs/climdiv/> | 1895–2023 | Public domain |
| nClimGrid-Daily, county area averages | `https://www.ncei.noaa.gov/data/nclimgrid-daily/access/averages/{YYYY}/{var}-{YYYYMM}-cty-scaled.csv` | 1991–2024 | Public domain |
| SEER county population | <https://seer.cancer.gov/popdata/> | 1969–2023, constant county definitions | Public use, no registration |
| BEA SAGDP1 | <https://apps.bea.gov/regional/downloadzip.htm> | 1997–2024, chained 2017 dollars | Public domain |
| ACS PUMS | <https://usa.ipums.org/usa/> | 2000 census 1% sample and the 2001–2024 ACS samples; variables read are listed in `LICENSE-DATA`. Bachelor's share: person-weighted, age 25+, `EDUC>=10` | **Free account required; extracts are not redistributable.** See `LICENSE-DATA` |
| CBSA delineations | `https://www2.census.gov/programs-surveys/metro-micro/geographies/reference-files/{2020,2023}/delineation-files/list1_{2020.xls,2023.xlsx}` | vintage union, see below | Public domain |
| State area, urbanisation | <https://www.census.gov/> | Census 2010 urban share | Public domain |
| TAXSIM 35 | <https://taxsim.nber.org/taxsim35/> | schedule built once and shipped; no call at run time | Free for research; cite Feenberg and Coutts (1993) |

The CBSA crosswalk is a **vintage union**: the 2020 delineation is the base, because it
preserves Connecticut's legacy counties, plus any CBSA code that exists only in 2023, which
is what LEHD uses for recoded metros. Taking 2023 alone loses Connecticut; taking 2020 alone
loses Cleveland and 53 other CBSAs.

Licensing of what ships here is in `LICENSE-DATA` (CC BY 4.0, plus the per-source terms
above).

**LEHD release matters for cell counts.** J2J is re-tabulated from noise-infused
microdata at every release, so two releases differ in *every* year, not just the newest
quarter: comparing R2025Q4 with R2026Q1 on the same-sector state panel, ~1% of cells
appear or disappear (3,213 vs. 3,377 out of ~688k, spread evenly over 2000–2023) and
~17% of common cells change their worker count by a symmetric ±1 or so. Coefficients are
unaffected (−0.00182 on both), but *N* cannot be matched to the cell across releases.
Everything shipped here is R2026Q1. Note also that the flow panels use the
destination-state (destination-CBSA) copy of each flow, sum LEHD's origin-sector rows
(`ind_level_orig="S"`) rather than its origin-industry aggregate rows, and keep rows with
`sEES=1`, `sEESEarn_Orig=1`, `sEESEarn_Dest=1`, `EES>0` — a filter that is exactly
equivalent to `EES>0` in every file, since suppressed cells carry `EES=0`.

## What is shipped, and what was cut

`data/` is 493 MB across 20 parquet files. The sources above are ~175 GB. The reduction,
with reasons:

| Cut | Size | Why it is safe |
|---|---|---|
| IRS SOI county/state migration | 1.0 GB | Entered the county panel through `how='left'` joins; not one of its 18 columns is read by any exhibit. |
| BEA county income | 4 MB | Same — the `income` column is never read. |
| BLS QCEW | 4.5 GB | Produced the natural-resource employment share, which was removed from every specification. |
| BEA Regional Price Parities | small | Merged into the state controls but never a regressor. |
| J2J `sa_f_gs_ns` / `sa_f_gs_n` variants | 8.5 GB | Beyond the state age-band panel distilled from `sa_f_gs_n` (shipped), read by nothing in this paper. |
| Raw metro gzips | 148.5 GB | Distilled into the per-CBSA flow panels already shipped. |
| ACS PUMS extract | 10.8 GB | Distilled into the two state bachelor's-share files. No person-level records ship. |
| Quarterly flow panels | 2.1 GB | Read by no exhibit of the paper. |
| `maxtemp` / `mintemp` / `precipitation` | 100 MB | Entered the county panel through an inner join; all four nClimDiv files share identical (county, year) keys, so the join was a no-op and dropping them cannot change the row set. |
| 28 of 32 county-panel columns | 36 MB | Only `county`, `year`, `avgtemp`, `population` are ever read, always through an explicit column whitelist. |

## Files

| File | Rows | What it is |
|---|---|---|
| `j2j_state_flows_annual` | 938k | State-pair × destination-sector × year flows, all movers, from LEHD's origin-industry aggregate rows (`ind_level_orig="A"`) |
| `j2j_state_flows_samesector` | 717k | Same, restricted to origin sector = destination sector |
| `j2j_state_flows_annual_allstable` | 997k | Adds short-nonemployment-gap (AQHire-S) moves; same aggregate rows |
| `j2j_metro_flows_annual` | see build log | CBSA-pair × destination-sector × year flows, all movers, from LEHD's origin-industry aggregate rows |
| `j2j_metro_flows_corridor_totals` | see build log | CBSA-pair × year all-industry corridor totals (LEHD `A/A` rows), the flow variable of the warmth-as-amenity analysis (Extended Data Table 7) |
| `j2j_metro_flows_samesector` | 7.0m | Same, same-sector only |
| `j2j_metro_flows_age_samesector` | 13.8m | Same-sector CBSA-pair × sector × age band × year, for the metro age bands of Fig. 2c |
| `j2j_state_flows_annual_byage` | 481k | State-pair × age band × year, for the state age bands of Fig. 2c |
| `county_panel` | 176k | County × year: `avgtemp`, `population`. Replaces the 32-column master panel |
| `state_avgtemp`, `metro_avgtemp` | 2.8k / 51k | nClimDiv population-weighted temperature |
| `state_climate_daily`, `metro_climate_daily` | 1.7k / 31k | nClimGrid-Daily aggregates, incl. degree days and threshold-day counts |
| `cbsa_county_crosswalk` | 2.0k | CBSA ↔ county, 2020/2023 vintage union, 993 CBSAs |
| `state_area`, `state_education` | 51 each | Land area (Census 2010); bachelor's-or-higher share of the 25+ population, ACS 2015–2019 (IPUMS microdata), for the cross-section. IPUMS-derived: see `LICENSE-DATA` |
| `state_education_annual` | 1,275 | The same bachelor's share by state × year, 2000–2024 (2000: census 1% sample; 2001–2004: the early ACS; 2005 on: the 1% ACS), for the mover controls. IPUMS-derived: see `LICENSE-DATA` |
| `state_urbanization`, `state_working_age` | 51 each | Urban share (Census 2010); working-age share |
| `state_gdp` | 484 | BEA SAGDP1 |

## Two things worth knowing

**Temperature units.** The nClimDiv files store Fahrenheit; the daily panels store both.
All conversion happens in `climatej2j/climate.py`, so every reported temperature
coefficient is per degree Celsius. Nothing else in the codebase divides by 1.8.

**Alaska and Hawaii.** nClimGrid-Daily is CONUS-only. In the daily panels AK and HI carry
values imputed from nClimDiv, flagged by the `source` column; the heat-exposure analysis
drops both states.
