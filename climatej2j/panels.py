"""J2J flow panels: the analysis sample.

One loader per tier. The tiers share a skeleton; where they differ, the difference is a
parameter here, not a fork:

  * the state tier drops rows missing an economic control (no jurisdiction currently
    lacks one, so this removes nothing);
  * the metro tier maps CBSA to state through the crosswalk to attach state-level controls.

Both tiers include DC -- see ``load_state_panel``.

Sample definition, common to both:
  unit          one cell per (origin, destination, destination sector, year)
  universe      LEHD J2JOD End-to-End Stable flows -- employed the full quarter at both
                the origin and the destination job
  outcome       log(avg_dest_earn) - log(avg_orig_earn)
  regressor     destination-minus-origin temperature, degrees Celsius
  weights       EES, the worker-migrant count; every regression is worker-migrant weighted
  filters       drop missing outcome/regressor/weight/controls; keep EES > 0
  window        config.YEAR_MIN-config.YEAR_MAX (2000-2023), applied explicitly here
                rather than left to the climate merge
"""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

import config
from . import climate, controls, io

STATE_ANNUAL = "j2j_state_flows_annual"
STATE_SAMESECTOR = "j2j_state_flows_samesector"
STATE_ALLSTABLE = "j2j_state_flows_annual_allstable"
METRO_ANNUAL = "j2j_metro_flows_annual"
METRO_SAMESECTOR = "j2j_metro_flows_samesector"

# First two-letter state code after the comma in a CBSA title, e.g.
# "New York-Newark-Jersey City, NY-NJ-PA" -> NY, "Steamboat Springs, CO Micro Area" -> CO.
# Anchoring this at end-of-string instead would silently fail on the "Micro Area" /
# "Metro Area" suffixes and drop those CBSAs' controls.
STATE_RE = re.compile(r",\s*([A-Z]{2})(?:[-\s]|$)")

ABBREV_TO_FIPS = {
    "AL": "01", "AK": "02", "AZ": "04", "AR": "05", "CA": "06", "CO": "08", "CT": "09",
    "DE": "10", "DC": "11", "FL": "12", "GA": "13", "HI": "15", "ID": "16", "IL": "17",
    "IN": "18", "IA": "19", "KS": "20", "KY": "21", "LA": "22", "ME": "23", "MD": "24",
    "MA": "25", "MI": "26", "MN": "27", "MS": "28", "MO": "29", "MT": "30", "NE": "31",
    "NV": "32", "NH": "33", "NJ": "34", "NM": "35", "NY": "36", "NC": "37", "ND": "38",
    "OH": "39", "OK": "40", "OR": "41", "PA": "42", "RI": "44", "SC": "45", "SD": "46",
    "TN": "47", "TX": "48", "UT": "49", "VT": "50", "VA": "51", "WA": "53", "WV": "54",
    "WI": "55", "WY": "56",
}

EARN_COLS = {
    "gross": ("avg_orig_earn", "avg_dest_earn"),
    "net": ("avg_orig_earn_net", "avg_dest_earn_net"),
    "net_state": ("avg_orig_earn_net_state", "avg_dest_earn_net_state"),
}


def _earnings_change(df: pd.DataFrame, basis: str) -> pd.Series:
    orig, dest = EARN_COLS[basis]
    return np.log(df[dest]) - np.log(df[orig])


# --------------------------------------------------------------------------- state


def load_state_panel(
    same_sector: bool = False,
    allstable: bool = False,
    climate_variant: str | None = None,
    earnings: str = "gross",
    drop_missing_controls: bool = True,
) -> pd.DataFrame:
    """State-pair panel with temperature difference, controls and cluster key.

    DC IS INCLUDED. ``controls.state_controls`` returns a complete DC row in every year,
    and DC has its own nClimDiv temperature via county 11001 -- it is not imputed from
    Maryland. Every same-sector state analysis is on one sample of 688,219 cells.

    ``drop_missing_controls`` governs whether rows lacking a control value are dropped.
    All 51 jurisdictions have complete controls, so it does not change N; it is retained
    as a guard against future gaps in the control set.

    ``climate_variant`` overrides the climate source for a single call -- the heat-exposure
    analysis passes ``"nclimgrid_daily"``.
    """
    if allstable:
        # The expanded panel counts stable + short-gap transitions in `n_stable` rather
        # than `EES`. Renamed here so every downstream weight reference stays uniform.
        name, sector_col = STATE_ALLSTABLE, "dest_sector"
    elif same_sector:
        name, sector_col = STATE_SAMESECTOR, "sector"
    else:
        name, sector_col = STATE_ANNUAL, "dest_sector"

    orig_e, dest_e = EARN_COLS[earnings]
    weight_src = "n_stable" if allstable else "EES"
    cols = ["year", "origin_state", "dest_state", sector_col, weight_src, orig_e, dest_e]
    df = io.read_pd(name, usecols=cols)
    df = df[config.in_window(df["year"])]
    renames = {}
    if sector_col != "dest_sector":
        renames[sector_col] = "dest_sector"
    if weight_src != "EES":
        renames[weight_src] = "EES"
    if renames:
        df = df.rename(columns=renames)

    df = climate.attach_state_temp_diff(df, variant=climate_variant)
    climate.report_merge_drops(df, "state")

    df["earnings_change"] = _earnings_change(df, earnings)
    df["state_pair"] = (
        df["origin_state"].astype(str) + "->" + df["dest_state"].astype(str)
    )

    df = controls.attach_state_control_diffs(df, as_int=True)

    keep = [
        "earnings_change", "temp_diff_c", "year", "dest_sector",
        "origin_state", "dest_state", "EES", "state_pair",
        *[f"{c}_diff" for c in controls.CONTROL_COLS],
    ]
    df = df[keep]

    subset = ["earnings_change", "temp_diff_c", "EES"]
    if drop_missing_controls:
        subset += [f"{c}_diff" for c in controls.CONTROL_COLS]
    df = df.dropna(subset=subset)
    return df[df["EES"] > 0].copy()


# --------------------------------------------------------------------------- metro


def cbsa_state_map() -> pd.DataFrame:
    """CBSA -> state FIPS, taken from the first state abbreviation in the CBSA title."""
    cw = io.read_pd(
        "cbsa_county_crosswalk",
        usecols=["cbsa_code", "cbsa_title"],
        dtype={"cbsa_code": str},
    ).drop_duplicates()
    cw["cbsa_code"] = cw["cbsa_code"].str.zfill(5)
    cw["state_abbrev"] = cw["cbsa_title"].apply(
        lambda t: (m.group(1) if (m := STATE_RE.search(str(t))) else None)
    )
    cw["state_fips"] = cw["state_abbrev"].map(ABBREV_TO_FIPS)
    return cw[["cbsa_code", "state_fips"]].dropna().drop_duplicates("cbsa_code")


def load_metro_panel(
    same_sector: bool = False,
    earnings: str = "gross",
    with_state_controls: bool = True,
    climate_source: str | None = None,
) -> pd.DataFrame:
    """CBSA-pair panel with temperature difference, state controls and cluster key."""
    name = METRO_SAMESECTOR if same_sector else METRO_ANNUAL
    sector_col = "sector" if same_sector else "dest_sector"

    orig_e, dest_e = EARN_COLS[earnings]
    cols = ["year", "origin_cbsa", "dest_cbsa", sector_col, "EES", orig_e, dest_e]
    df = io.read_pd(name, usecols=cols, dtype={"origin_cbsa": str, "dest_cbsa": str})
    df = df[config.in_window(df["year"])]
    if sector_col != "dest_sector":
        df = df.rename(columns={sector_col: "dest_sector"})
    for c in ("origin_cbsa", "dest_cbsa"):
        df[c] = df[c].astype(str).str.zfill(5)

    df = climate.attach_metro_temp_diff(df, source=climate_source)
    climate.report_merge_drops(df, "metro")
    # Rows without a metro temperature (~a quarter: nonmetro areas, post-2023) fail the
    # final dropna below whatever happens next, and every later merge is a one-to-one
    # lookup, so dropping them here changes no retained row -- it only keeps the ~11m-row
    # all-mover panel from being copied through four more merges at full size.
    df = df[df["temp_diff_c"].notna()]

    df["earnings_change"] = _earnings_change(df, earnings)
    # Only the differences are ever read from the metro panel, so each pair of levels is
    # dropped as soon as its difference exists (here and after the controls below). This
    # changes no value or row; it keeps the 11m-row all-mover panel within ~9 GB.
    df = df.drop(columns=["dest_temp", "origin_temp", orig_e, dest_e])

    cmap = cbsa_state_map()
    df = df.merge(
        cmap.rename(columns={"cbsa_code": "dest_cbsa", "state_fips": "dest_state"}),
        on="dest_cbsa", how="left",
    ).merge(
        cmap.rename(columns={"cbsa_code": "origin_cbsa", "state_fips": "origin_state"}),
        on="origin_cbsa", how="left",
    )

    if with_state_controls:
        df = controls.attach_state_control_diffs(df, as_int=False)
        df = df.drop(columns=[f"{side}_{c}" for side in ("dest", "origin")
                              for c in controls.CONTROL_COLS])

    # Infinities from log(0) earnings become NaN, and
    # rows whose CBSA could not be mapped to a state are dropped so all three columns are
    # estimated on a common sample. Note the metro tier does NOT drop on the economic
    # controls themselves (unlike the state tier) -- every mapped CBSA has them.
    df = df.replace([np.inf, -np.inf], np.nan)
    subset = ["earnings_change", "temp_diff_c", "EES"]
    if with_state_controls:
        subset += ["origin_state", "dest_state"]
    df = df.dropna(subset=subset)
    df = df[df["EES"] > 0].copy()
    df["metro_pair"] = df["origin_cbsa"] + "->" + df["dest_cbsa"]
    return df
