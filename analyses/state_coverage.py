"""The gradient on the states LEHD observes in every year.

LEHD coverage is incomplete at both ends of the 2000-2023 window, because a state enters J2J
only while it shares its unemployment-insurance records with the Census Bureau: 41 states
report in 2000 and all 51 only in 2010-2015; Massachusetts enters in 2010, Alaska's
data-sharing agreement lapsed after 2016Q1, and Michigan's series ends in 2021Q3. A missing
state drops out as both origin and destination, since a job-to-job move needs wage records
at both ends. Year fixed effects absorb the resulting level shifts but not the changing mix
of corridors, so this re-estimates the three main specifications on samples that hold
coverage fixed:

  state  the full sample; the states observed in every year of the window (computed from
         the data -- 40 of them); dropping the three late or lapsed large states (AK, MA,
         MI); and 2010-2015, the years in which all 51 report
  metro  the full sample; the CBSAs assigned to those always-observed states

Backs the Methods statement on state coverage (no table or figure).

Saves outputs/estimates/state_coverage.json and a readable outputs/state_coverage.txt.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config
from climatej2j import panels, results
from climatej2j.estimate import wls_absorbed, wls_dense
from climatej2j.exhibit import J2J_BASE, Spec

NAME = "state_coverage"
ECON = ["ln_pop_diff", "pop_density_diff", "pct_bachelors_diff"]
LATE_OR_LAPSED = {2, 25, 26}    # Alaska, Massachusetts, Michigan
COLUMNS = ["uncontrolled", "+ controls", "+ origin & destination FE"]

SPEC = Spec(
    **{**J2J_BASE,
       "sample": "Same-sector panels of the main specification, restricted four ways at "
                 "state level (full; the states present in every year of 2000-2023; "
                 "dropping AK, MA and MI; 2010-2015 only) and two at metro level (full; "
                 "CBSAs assigned to the always-present states). Restrictions apply to origin "
                 "and destination alike.",
       "standard_errors": "Cluster-robust on the origin-destination pair"},
    asset=NAME,
    paper="Methods (state coverage)",
    order=140,
    title="The gradient on the states LEHD observes in every year",
    controls="The second specification adds the state control differences; the third adds "
             "origin and destination fixed effects instead",
    inputs=("j2j_state_flows_samesector", "j2j_metro_flows_samesector", "state_avgtemp",
            "metro_avgtemp", "cbsa_county_crosswalk", "county_panel", "state_area",
            "state_education_annual"),
    notes="The always-present set is computed from the data rather than listed, so it "
          "follows the LEHD release.",
)


def _always_present(df) -> set[int]:
    years = df.groupby("origin_state")["year"].nunique()
    return set(years[years == years.max()].index)


def _both(df, codes):
    return df[df["origin_state"].astype(int).isin(codes)
              & df["dest_state"].astype(int).isin(codes)]


def _state_fits(df):
    return [wls_dense(df, regs, fe_cols=fe, cluster_col="state_pair") for regs, fe in (
        (["temp_diff_c"], ["year", "dest_sector"]),
        (["temp_diff_c", *ECON], ["year", "dest_sector"]),
        (["temp_diff_c"], ["year", "dest_sector", "origin_state", "dest_state"]))]


def _metro_fits(df):
    return [wls_absorbed(df, regs, fe_cols=fe, cluster_col="metro_pair") for regs, fe in (
        (["temp_diff_c"], ["year", "dest_sector"]),
        (["temp_diff_c", *ECON], ["year", "dest_sector"]),
        (["temp_diff_c"], ["year", "dest_sector", "origin_cbsa", "dest_cbsa"]))]


def build():
    state = panels.load_state_panel(same_sector=True)
    balanced = _always_present(state)
    everyone = set(state["origin_state"].unique())
    state_rows = [(label, _state_fits(df), len(df)) for label, df in (
        ("Full sample", state),
        (f"States present in every year ({len(balanced)})", _both(state, balanced)),
        ("Dropping AK, MA, MI", _both(state, everyone - LATE_OR_LAPSED)),
        ("2010-2015 only (all 51 present)", state[state["year"].between(2010, 2015)]),
    )]
    del state          # the metro panel is ~7x larger; load it only once this is freed

    metro = panels.load_metro_panel(same_sector=True)
    metro_rows = [(label, _metro_fits(df), len(df)) for label, df in (
        ("Full sample", metro),
        (f"CBSAs in the {len(balanced)} always-present states", _both(metro, balanced)),
    )]
    return state_rows, metro_rows


def results_of(state_rows, metro_rows) -> dict:
    def block(rows):
        return [{"sample": label, "nobs": int(n), "cells": [results.cell(m) for m in models]}
                for label, models, n in rows]
    return {"columns": COLUMNS, "state": block(state_rows), "metro": block(metro_rows)}


def summary(res) -> str:
    lines = ["Temperature gradient by state-coverage restriction (coefficient, cluster SE)",
             "Columns: " + " | ".join(COLUMNS), ""]
    for tier in ("state", "metro"):
        lines.append(tier.capitalize())
        for r in res[tier]:
            cells = "  ".join(f"{c['b']:+.5f} ({c['se']:.5f})" for c in r["cells"])
            lines.append(f"  {r['sample']:44s} {cells}  N={r['nobs']:,}")
        lines.append("")
    return "\n".join(lines)


def main() -> None:
    res = results_of(*build())
    results.save(NAME, res)
    text = summary(res)
    path = config.OUT / "state_coverage.txt"
    path.write_text(text + "\n")
    print(text)
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
