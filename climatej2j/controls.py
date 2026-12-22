"""State economic and demographic controls, measured in each flow's own year.

Three controls enter the mover regressions as destination-minus-origin differences: log
population, population density, and the bachelor's-or-higher share of the 25+ population.
Each is measured in the year of the flow:

  * population: the sum of SEER county population, under the same county mask the
    temperature series uses (non-null population AND non-null nClimDiv temperature);
  * density: that population over Census 2010 land area (fixed), so it moves with
    population;
  * bachelor's share: the ACS share for the year, from IPUMS microdata (the 2000 census 1%
    sample for 2000), built by ``pums_state_education_annual.py`` in the authors' pipeline.

The metro panels take the controls of the state each CBSA is assigned to (``panels``), so for
metro moves they are state-level differences, zero for two metros in the same state.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import io

CONTROL_COLS = ["ln_pop", "pop_density", "pct_bachelors"]

# Row labels used in printed summaries.
CONTROL_LABELS = {
    "temp_diff_c": "Temperature difference ($^\\circ$C)",
    "ln_pop_diff": "Log population difference",
    "pop_density_diff": "Population density difference",
    "pct_bachelors_diff": "Bachelor's share difference",
}


def _state_population_by_year() -> pd.DataFrame:
    cp = io.read_pd(
        "county_panel",
        usecols=["county", "year", "population", "avgtemp"],
        dtype={"county": str},
    )
    cp["state_fips"] = cp["county"].str.zfill(5).str[:2]
    cp = cp.dropna(subset=["population", "avgtemp"])
    return cp.groupby(["state_fips", "year"], as_index=False).agg(pop=("population", "sum"))


def state_controls() -> pd.DataFrame:
    """``[state_fips, year, ln_pop, pop_density, pct_bachelors]``, one row per state-year,
    for all 50 states and DC."""
    area = io.read_pd("state_area", dtype={"state_fips": str})
    edu = io.read_pd("state_education_annual", dtype={"state_fips": str},
                     usecols=["state_fips", "year", "pct_bachelors"])
    for df in (area, edu):
        df["state_fips"] = df["state_fips"].str.zfill(2)

    out = _state_population_by_year().merge(edu, on=["state_fips", "year"], how="inner")
    out = out.merge(area, on="state_fips", how="left")
    out["ln_pop"] = np.log(out["pop"])
    out["pop_density"] = out["pop"] / out["land_area_sq_mi"]
    return out[["state_fips", "year", *CONTROL_COLS]].reset_index(drop=True)


def attach_state_control_diffs(
    df: pd.DataFrame,
    origin_col: str = "origin_state",
    dest_col: str = "dest_state",
    as_int: bool = True,
) -> pd.DataFrame:
    """Merge origin/destination controls for the flow's year and form
    destination-minus-origin differences ``<control>_diff``."""
    controls = state_controls()
    key = controls["state_fips"].astype(int) if as_int else controls["state_fips"]
    controls = controls.assign(_key=key)

    dest = controls.rename(columns={c: f"dest_{c}" for c in CONTROL_COLS}).rename(
        columns={"_key": dest_col})[[dest_col, "year"] + [f"dest_{c}" for c in CONTROL_COLS]]
    orig = controls.rename(columns={c: f"origin_{c}" for c in CONTROL_COLS}).rename(
        columns={"_key": origin_col})[[origin_col, "year"] + [f"origin_{c}" for c in CONTROL_COLS]]

    out = (df.merge(dest, on=[dest_col, "year"], how="left")
             .merge(orig, on=[origin_col, "year"], how="left"))
    for c in CONTROL_COLS:
        out[f"{c}_diff"] = out[f"dest_{c}"] - out[f"origin_{c}"]
    return out
