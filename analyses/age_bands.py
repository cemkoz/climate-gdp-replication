"""The temperature gradient by age band.

Re-estimates the baseline specification separately within each LEHD age band, at state and
metro level, and once more pooling every band under 65. If moves to warm places were the
beginning of retirement, the gradient would be concentrated among the oldest workers.

The two levels use different LEHD files, so their specifications differ slightly: the state
age file has no sector detail (all movers, year fixed effects only); the metro file is the
same-sector age panel (year and sector fixed effects, as in the main specification).

Feeds Fig. 2c.

Saves outputs/estimates/age_bands.json.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np

import config
from climatej2j import climate, io, results
from climatej2j.estimate import wls_absorbed
from climatej2j.exhibit import J2J_BASE, Spec

NAME = "age_bands"

AGE_LABELS = {
    "A01": "14-18", "A02": "19-21", "A03": "22-24", "A04": "25-34",
    "A05": "35-44", "A06": "45-54", "A07": "55-64", "A08": "65+",
}
AGE_ORDER = list(AGE_LABELS)
UNDER_65 = AGE_ORDER[:-1]

SPEC = Spec(
    **{**J2J_BASE,
       "sample": "LEHD age-band panels, estimated separately within each band A01-A08 and "
                 "for A01-A07 pooled, 2000-2023. State: the sex-by-age J2JOD file, all "
                 "movers (no sector detail). Metro: the same-sector age panel.",
       "fixed_effects": "State: year only. Metro: year and common sector."},
    asset=NAME,
    paper="Fig. 2c",
    order=70,
    title="The temperature gradient by age band",
    controls="None",
    inputs=("j2j_state_flows_annual_byage", "j2j_metro_flows_age_samesector",
            "state_avgtemp", "metro_avgtemp"),
)


def state_panel():
    df = io.read_pd("j2j_state_flows_annual_byage")
    df = df[config.in_window(df["year"])]
    df = climate.attach_state_temp_diff(df)
    df["earnings_change"] = np.log(df["avg_dest_earn"]) - np.log(df["avg_orig_earn"])
    df["state_pair"] = df["origin_state"].astype(str) + "->" + df["dest_state"].astype(str)
    return df.replace([np.inf, -np.inf], np.nan)


def metro_age_panel():
    # Same-sector cells: origin sector == destination sector, so the single `sector`
    # column is the common sector; renamed to dest_sector for the shared estimator.
    df = io.read_pd(
        "j2j_metro_flows_age_samesector",
        dtype={"origin_cbsa": str, "dest_cbsa": str, "sector": str, "agegrp": str},
    ).rename(columns={"sector": "dest_sector"})
    df = df[config.in_window(df["year"])]
    for c in ("origin_cbsa", "dest_cbsa"):
        df[c] = df[c].astype(str).str.zfill(5)
    df = climate.attach_metro_temp_diff(df)
    df["earnings_change"] = np.log(df["avg_dest_earn"]) - np.log(df["avg_orig_earn"])
    df["metro_pair"] = df["origin_cbsa"] + "->" + df["dest_cbsa"]
    return df.replace([np.inf, -np.inf], np.nan).dropna(
        subset=["earnings_change", "temp_diff_c"]
    )


def _state_fit(df):
    return wls_absorbed(df, ["temp_diff_c"], fe_cols=["year"], cluster_col="state_pair")


def _metro_fit(df):
    return wls_absorbed(
        df, ["temp_diff_c"], fe_cols=["year", "dest_sector"], cluster_col="metro_pair"
    )


def build():
    sdf, mdf = state_panel(), metro_age_panel()
    rows = []
    for age in AGE_ORDER:
        rows.append((
            AGE_LABELS[age],
            _state_fit(sdf[sdf["agegrp"] == age]),
            _metro_fit(mdf[mdf["agegrp"] == age]),
        ))
    excl = (
        "Exclude 65+ (under 65)",
        _state_fit(sdf[sdf["agegrp"].isin(UNDER_65)]),
        _metro_fit(mdf[mdf["agegrp"].isin(UNDER_65)]),
    )
    return rows, excl


def results_of(rows, excl) -> dict:
    return {"rows": [{"band": label, "state": results.coef(s), "metro": results.coef(m)}
                     for label, s, m in rows + [excl]]}


def main() -> None:
    res = results_of(*build())
    results.save(NAME, res)
    for r in res["rows"]:
        print(f"  {r['band']:24s} state={r['state']['beta']:+.5f} "
              f"metro={r['metro']['beta']:+.5f}")


if __name__ == "__main__":
    main()
