"""The state cross-section behind Fig. 1a and Extended Data Table 1.

The paper's motivating fact: across US states, warmer places are only slightly poorer, and
the gradient is far too small to be consistent with the damage estimates in the climate
literature. One observation per state, everything averaged over 2015-2019.

Sample is the **contiguous 48** -- Alaska, Hawaii and DC are dropped. Temperature enters in
degrees Celsius via a LEVEL conversion, (F - 32) / 1.8, not the difference conversion used
for the J2J panels, because here the regressor is a level rather than a gap.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import io

YEARS = range(2015, 2020)

# Contiguous 48: drop Alaska, Hawaii and the District of Columbia.
NON_CONTIGUOUS = {"02", "15", "11"}

SPEC_COLUMNS = [
    ["mean_temp"],
    ["mean_temp", "ln_pop", "pop_density", "pct_bachelors"],
    ["mean_temp", "ln_pop", "pop_density", "pct_bachelors",
     "pct_urban", "working_age_share"],
]

LABELS = {
    "mean_temp": "Mean temperature",
    "ln_pop": "ln(Population)",
    "pop_density": "Population density",
    "pct_bachelors": "\\% Bachelor's degree",
    "pct_urban": "\\% Urban population",
    "working_age_share": "Working-age share",
    "const": "Constant",
}


def _state_gdp() -> pd.DataFrame:
    """BEA real GDP by state, averaged over YEARS. Values are millions of dollars."""
    raw = io.read_pd("state_gdp")
    raw["GeoFIPS"] = raw["GeoFIPS"].astype(str).str.strip().str.strip('"')
    raw["LineCode"] = pd.to_numeric(raw["LineCode"], errors="coerce")

    gdp = raw[raw["LineCode"] == 1].copy()
    gdp = gdp[gdp["GeoFIPS"].str.match(r"^[0-5]\d000$")]
    gdp = gdp[gdp["GeoFIPS"] != "00000"]
    gdp["state_fips"] = gdp["GeoFIPS"].str[:2]

    cols = [str(y) for y in YEARS]
    for c in cols:
        gdp[c] = pd.to_numeric(gdp[c], errors="coerce")
    gdp["real_gdp"] = gdp[cols].mean(axis=1)
    return gdp[["state_fips", "real_gdp"]]


def _pop_and_temp() -> pd.DataFrame:
    """Population-weighted mean state temperature and mean annual population."""
    df = io.read_pd("county_panel", usecols=["county", "year", "avgtemp", "population"])
    df["county"] = df["county"].astype(str).str.zfill(5)
    df["state_fips"] = df["county"].str[:2]
    df = df[df["year"].isin(YEARS)].dropna(subset=["avgtemp", "population"])

    df["weighted"] = df["avgtemp"] * df["population"]
    state = df.groupby("state_fips", as_index=False).agg(
        total_pop=("population", "sum"), weighted=("weighted", "sum")
    )
    state["mean_temp"] = state["weighted"] / state["total_pop"]
    state["avg_pop"] = state["total_pop"] / len(list(YEARS))
    return state[["state_fips", "mean_temp", "avg_pop"]]


def build() -> pd.DataFrame:
    """One row per contiguous state, ready for the three specifications."""
    df = _state_gdp().merge(_pop_and_temp(), on="state_fips")

    area = io.read_pd("state_area", dtype={"state_fips": str})
    edu = io.read_pd("state_education", dtype={"state_fips": str})
    urban = io.read_pd("state_urbanization", dtype={"state_fips": str})
    wa = io.read_pd("state_working_age", dtype={"state_fips": str})
    for extra in (area, edu, urban, wa):
        extra["state_fips"] = extra["state_fips"].str.zfill(2)
        df = df.merge(extra, on="state_fips", how="left")

    df["gdppc"] = df["real_gdp"] * 1e6 / df["avg_pop"]
    df["ln_gdppc"] = np.log(df["gdppc"])
    df["ln_pop"] = np.log(df["avg_pop"])
    df["pop_density"] = df["avg_pop"] / df["land_area_sq_mi"]

    # Level conversion: the regressor is a temperature LEVEL, so the 32-degree offset
    # matters. (The J2J panels difference two temperatures, where it cancels.)
    df["mean_temp"] = (df["mean_temp"] - 32.0) / 1.8

    # Two-letter code for the scatter labels.
    from .panels import ABBREV_TO_FIPS
    df["abbrev"] = df["state_fips"].map({v: k for k, v in ABBREV_TO_FIPS.items()})

    df = df[~df["state_fips"].isin(NON_CONTIGUOUS)]
    return df.reset_index(drop=True)


def run_specs(df: pd.DataFrame):
    """The three progressive OLS specifications, HC1 standard errors."""
    import statsmodels.api as sm

    out = []
    for cols in SPEC_COLUMNS:
        X = sm.add_constant(df[cols])
        out.append(sm.OLS(df["ln_gdppc"], X).fit(cov_type="HC1"))
    return out
