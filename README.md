# Replication package — *Climate variation in the United States reveals small effects of permanent warming on economic activity*

Jonathan B. Berk (Stanford University and NBER) · Jules H. van Binsbergen (University of
Pennsylvania and NBER) · Cem Kozanoglu (Stanford University)

## Download and run

**[Download the complete replication package (v2.0.0, 493 MB)](https://github.com/cemkoz/climate-gdp-replication/releases/download/v2.0.0/climate_gdp_replication.zip)**

The ZIP includes the code and all 20 aggregate data files. Unzip it, open the
`climate_gdp_replication` folder in a terminal and run the commands below.
The GitHub source tree and the automatic source archives contain the code and
documentation only. If you cloned this repository, copy the `data/` folder from the ZIP
into the repository root before running the analyses.

See the [release notes](https://github.com/cemkoz/climate-gdp-replication/releases/tag/v2.0.0) for the SHA-256 checksum,
[DATA.md](DATA.md) for sources and [LICENSE-DATA](LICENSE-DATA) for use terms.

The package reproduces every figure and Extended Data table of the paper from the shipped data, together
with the numbers its text quotes.

```bash
pip install -r requirements.txt
python run_all.py                 # ~15 min -> outputs/
```

That is the whole thing. No network access, no raw-data download, no R, no LaTeX, no
credentials, no database, no compiler.

## What it produces

| File in `outputs/` | Paper |
|---|---|
| `Fig1.pdf`, `Fig1.png` | Figure 1 |
| `Fig2.pdf`, `Fig2.png` | Figure 2 |
| `EDFig1.pdf`, `EDFig1.png` | Extended Data Fig. 1 |
| `figure_data.json` | every value plotted in those three figures (source data) |
| `Extended_Data.tex` | Extended Data Tables 1–8, with their captions |
| `paper_numbers.txt` | the numbers quoted in the text: the Florida–Wisconsin comparison, metro coverage, and the gradients |
| `state_coverage.txt` | the sensitivity analysis on LEHD's state coverage described in Methods |
| `estimates/*.json` | every estimate, at full precision, one file per analysis |

**Not included:** the manuscript. The one exception is the Extended Data file:
`exhibits/extended_data_template.tex` is that file as written, and
`exhibits/extended_data.py` regenerates every number in it from the estimates. The output
compiles standalone with pdfLaTeX.

**Not included:** the raw data. The upstream sources total ~175 GB; `data/` is the 493 MB of
derived files the analyses actually read. `stage0_raw/build_inputs.py` is the script that
performed that reduction, shipped so you can see exactly what was dropped and why.

## How it runs

```
python run_all.py                    # everything
python run_all.py --only age_bands   # re-estimate one analysis, then redraw the exhibits
python run_all.py --exhibits-only    # redraw from outputs/estimates/, no estimation
```

1. Each script in `analyses/` estimates one thing and saves it to
   `outputs/estimates/<name>.json`. Each runs in its own Python process.
2. `tools/paper_numbers.py` writes the numbers the text quotes.
3. `exhibits/figures.py` draws Figures 1–2 and Extended Data Fig. 1, and
   `exhibits/extended_data.py` fills Extended Data Tables 1–8. Neither estimates anything;
   each has an `assemble()` function stating which estimate goes where.

Any script can also be run on its own, e.g. `python analyses/state_movers.py`.

## Where to start reading

| If you want to know | Read |
|---|---|
| Which analysis feeds a figure or table, on what specification | **`EXHIBITS.md`** |
| Where the data came from, and on what terms | **`DATA.md`**, **`LICENSE-DATA`** |
| How a coefficient is actually computed | `climatej2j/estimate.py` |
| Which sample restrictions apply | `climatej2j/panels.py` |
| How the state controls are built | `climatej2j/controls.py` |

`EXHIBITS.md` is generated from the `SPEC` block each analysis declares, so it states what
the code does rather than what someone remembered it doing.

## Layout

```
run_all.py            run every analysis, then draw the exhibits
config.py             paths, the 2000-2023 window, the climate series
LICENSE               MIT, for the code
LICENSE-DATA          terms for data/, by source
CITATION.cff          machine-readable citation metadata
climatej2j/           the shared core -- all estimation lives here
  panels.py             the analysis sample: universe, filters, merges
  estimate.py           WLS, cluster-robust SEs, fixed-effect absorption
  climate.py            temperature series and the AK/HI fallback
  controls.py           state economic/demographic controls, by year
  crosssection.py       the state cross-section of GDP and temperature
  results.py            saving and loading the estimates
analyses/             one file per analysis; each saves outputs/estimates/<name>.json
exhibits/             figures.py, extended_data.py and the Extended Data template
tools/                paper_numbers.py -- the numbers quoted in the text
stage0_raw/           build_inputs.py -- how data/ was reduced from the raw sources
data/                 shipped inputs, zstd parquet (493 MB, 20 files)
outputs/              where run_all.py writes; empty until you run it
```

Analyses are thin because every estimation decision lives in `climatej2j/`, so there is one
implementation of the regression to audit.

## The specification, in brief

The mover analyses estimate one equation on LEHD job-to-job flows:

```
dlog(earnings)_odst = a + b * dT_odt + tau_t + sigma_s + e_odst
```

for a move from origin `o` to destination `d` in sector `s` and year `t`, where `dT` is the
destination-minus-origin population-weighted mean annual temperature. Each observation is a
flow cell; regressions are weighted by `EES`, the worker-migrant count, so `b` describes the
average *mover*. Standard errors are cluster-robust on the origin–destination pair.

**Units.** `b` is per **degree Celsius**. The NOAA inputs are Fahrenheit; the conversion
happens in exactly one place, `climatej2j/climate.py`.

**Sample.** End-to-End Stable flows only — the worker is employed the full quarter at both
the origin and the destination job, so there is no nonemployment gap. 2000–2023: J2J runs to
2024 but county temperature ends in 2023. LEHD coverage is incomplete at both ends of the
window (41 states report in 2000, all 51 only in 2010–2015); `analyses/state_coverage.py`
re-estimates the main specifications holding coverage fixed.

**Controls.** Log population, population density and the bachelor's share, each measured in
the year of the move (SEER population and density by year; the ACS bachelor's share by year,
with the 2000 census 1% sample for 2000), entered as destination-minus-origin differences.
The cross-section (Fig. 1a, Extended Data Table 1) uses 2015–2019 averages by construction.

**Climate.** NOAA nClimDiv monthly county temperatures, population-weighted to states and
CBSAs. The heat-exposure analysis (Extended Data Table 3) needs degree days and hot-day
counts, so it reads NOAA nClimGrid-Daily instead (contiguous states only).

## Rebuilding the data from source (optional)

`data/` is shipped, so this is not needed to reproduce the paper.
`stage0_raw/build_inputs.py` documents and performs the reduction from the original sources
(~175 GB of LEHD J2J, ACS PUMS, NOAA and Census files) down to what is here. It needs the
full project data tree, which is not part of this package; `DATA.md` gives the download
location and terms for every source.

## Requirements

Python 3.11 or newer — developed and tested on 3.13 — and the pinned packages in
`requirements.txt` (pandas, polars, numpy, scipy, statsmodels, matplotlib, pyarrow).
Each analysis runs in its own process, so peak memory is that of the largest one, about
8.5 GB (`analyses/age_bands.py` and `analyses/sector_switchers.py`, which load the largest
panels); 16 GB of RAM is comfortable if little else is running. Roughly 1 GB of free disk
beyond the unpacked package.

## Licence and citation

Code: MIT (`LICENSE`). Derived data: CC BY 4.0, except the two IPUMS-derived files, which
are provided under IPUMS's own terms solely to reproduce this paper's exhibits and may not
be redistributed; `LICENSE-DATA` lists them and gives every source's terms. Everything else
derives from public-domain U.S. government data. Machine-readable citation metadata is in
`CITATION.cff`.
