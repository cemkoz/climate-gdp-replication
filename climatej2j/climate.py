"""Temperature series.

Two sources, both population-weighted from county to state / CBSA:

  nclimdiv         NOAA nClimDiv monthly. The series the paper is estimated on, apart from
                   the heat-exposure analysis. 50 states + DC.
  nclimgrid_daily  NOAA nClimGrid-Daily county area averages collapsed to county-year,
                   then population-weighted. **CONUS only** -- Alaska and Hawaii have no
                   nClimGrid-Daily coverage and carry values imputed from the nClimDiv
                   monthly series, flagged in the panel's `source` column. Read only by the
                   heat-exposure analysis (Extended Data Table 3), whose degree days and
                   hot-day counts need daily data.

Everything downstream consumes ``temp_c`` in DEGREES CELSIUS. The nClimDiv files are
stored in Fahrenheit and divided by 1.8 here; the daily panels already carry a Celsius
column. Doing the conversion in one place is deliberate -- the per-degree-Celsius units of
every temperature coefficient in the paper depend on it.
"""

from __future__ import annotations

import pandas as pd

from config import climate_source
from . import io

STATE_FILES = {
    "nclimdiv": "state_avgtemp",
    "nclimgrid_daily": "state_climate_daily",
}
METRO_FILES = {
    "nclimdiv": "metro_avgtemp",
    "nclimgrid_daily": "metro_climate_daily",
}


def state_temps(source: str | None = None, variant: str | None = None) -> pd.DataFrame:
    """Return state-year temperature as ``[state_fips, year, temp_c]``.

    ``variant`` overrides the source for a single call.
    """
    key = variant or source or climate_source()

    if key.startswith("nclimdiv"):
        df = io.read_pd(STATE_FILES[key], usecols=["state_fips", "year", "avgtemp"])
        df["temp_c"] = df["avgtemp"] / 1.8
        out = df[["state_fips", "year", "temp_c"]].copy()
    else:
        df = io.read_pd(
            STATE_FILES[key], usecols=["state_fips", "year", "avgtemp_daily_c"]
        )
        out = df.rename(columns={"avgtemp_daily_c": "temp_c"})[
            ["state_fips", "year", "temp_c"]
        ].copy()

    out["state_fips"] = out["state_fips"].astype(int)
    return out


def metro_temps(source: str | None = None) -> pd.DataFrame:
    """Return CBSA-year temperature as ``[cbsa_code, year, temp_c]``, zero-padded."""
    key = source or climate_source()

    if key == "nclimdiv":
        df = io.read_pd(
            METRO_FILES[key],
            usecols=["cbsa_code", "year", "avgtemp"],
            dtype={"cbsa_code": str},
        )
        df["temp_c"] = df["avgtemp"] / 1.8
    else:
        df = io.read_pd(
            METRO_FILES[key],
            usecols=["cbsa_code", "year", "avgtemp_daily_c"],
            dtype={"cbsa_code": str},
        )
        df = df.rename(columns={"avgtemp_daily_c": "temp_c"})

    out = df[["cbsa_code", "year", "temp_c"]].copy()
    out["cbsa_code"] = out["cbsa_code"].astype(str).str.zfill(5)
    return out


def attach_state_temp_diff(
    df: pd.DataFrame, source: str | None = None, variant: str | None = None
) -> pd.DataFrame:
    """Merge origin/destination state temperatures and derive ``temp_diff_c``."""
    temps = state_temps(source, variant)
    dest = temps.rename(columns={"state_fips": "dest_state", "temp_c": "dest_temp"})
    orig = temps.rename(columns={"state_fips": "origin_state", "temp_c": "origin_temp"})
    out = df.merge(dest, on=["dest_state", "year"], how="left")
    out = out.merge(orig, on=["origin_state", "year"], how="left")
    out["temp_diff_c"] = out["dest_temp"] - out["origin_temp"]
    return out


def attach_metro_temp_diff(df: pd.DataFrame, source: str | None = None) -> pd.DataFrame:
    temps = metro_temps(source)
    dest = temps.rename(columns={"cbsa_code": "dest_cbsa", "temp_c": "dest_temp"})
    orig = temps.rename(columns={"cbsa_code": "origin_cbsa", "temp_c": "origin_temp"})
    out = df.merge(dest, on=["dest_cbsa", "year"], how="left")
    out = out.merge(orig, on=["origin_cbsa", "year"], how="left")
    out["temp_diff_c"] = out["dest_temp"] - out["origin_temp"]
    return out


# The four mutually comparable exposure measures of Extended Data Table 3. All are built from
# the same daily county grid and population-weighted identically, which is what makes the
# per-standard-deviation column meaningful across rows.
DAILY_MEASURES = {
    "temp_c": "avgtemp_daily_c",
    "cdd": "cdd_daily",
    "hdd": "hdd_daily",
    "hot30": "days_tmax_gt_30c",
}


def daily_measures(level: str) -> pd.DataFrame:
    """Daily-derived exposure measures by state or CBSA year.

    ``level`` is "state" or "metro". Returns the key column plus one column per entry in
    ``DAILY_MEASURES``, named by its short key.
    """
    if level == "state":
        key, rel = "state_fips", "state_climate_daily"
    else:
        key, rel = "cbsa_code", "metro_climate_daily"

    df = io.read_pd(rel, usecols=[key, "year", *DAILY_MEASURES.values()])
    df = df.rename(columns={v: k for k, v in DAILY_MEASURES.items()})
    if level == "state":
        df[key] = df[key].astype(int)
    else:
        df[key] = df[key].astype(str).str.zfill(5)
    return df


def attach_daily_diffs(
    df: pd.DataFrame, level: str, origin_col: str, dest_col: str
) -> pd.DataFrame:
    """Merge origin/destination daily measures and form destination-minus-origin diffs."""
    m = daily_measures(level)
    key = m.columns[0]
    names = list(DAILY_MEASURES)

    dest = m.rename(columns={key: dest_col, **{n: f"d_{n}" for n in names}})
    orig = m.rename(columns={key: origin_col, **{n: f"o_{n}" for n in names}})
    out = df.merge(dest, on=[dest_col, "year"], how="left")
    out = out.merge(orig, on=[origin_col, "year"], how="left")
    for n in names:
        out[f"{n}_diff"] = out[f"d_{n}"] - out[f"o_{n}"]
    return out


def report_merge_drops(df: pd.DataFrame, label: str, weight_col: str = "EES") -> None:
    """Report what the temperature merge dropped, by reason, instead of letting rows
    vanish silently (AUDIT-FIX F10 in the original pipeline). Copy-pasted four times
    there; defined once here."""
    missing = df[df["temp_diff_c"].isna()]
    if missing.empty:
        return
    total_w = float(df[weight_col].sum())
    print(
        f"[temp merge:{label}] dropped {len(missing):,} of {len(df):,} cells "
        f"({100 * missing[weight_col].sum() / total_w:.2f}% of {weight_col})"
    )
