"""Earnings changes net of tax.

Re-estimates the baseline and controls specifications, at state and metro level, with each
cell's origin and destination earnings replaced by take-home pay: net of state income tax
only, and net of state and federal income tax and the employee share of payroll tax.
Liabilities come from NBER TAXSIM 35, evaluated on each quarterly cell's own annualised
earnings in the state and calendar year of each paycheck, as a single filer with no
dependents and no other income; the net earnings ship precomputed in the flow panels.

Feeds Fig. 2b (the two net-of-tax rows) and Extended Data Table 2 (the net rows and the
net-of-all-tax mean premium).

Saves outputs/estimates/after_tax.json.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from climatej2j import panels, results
from climatej2j.estimate import wls_absorbed, wls_dense
from climatej2j.exhibit import J2J_BASE, Spec

NAME = "after_tax"
ECON = ["ln_pop_diff", "pop_density_diff", "pct_bachelors_diff"]
BASES = ("net_state", "net")       # net of state income tax; net of all tax

SPEC = Spec(
    **{**J2J_BASE,
       "outcome": "Within-worker change in mean quarterly TAKE-HOME earnings, net of state "
                  "income tax, or net of state and federal income tax and employee payroll "
                  "tax",
       "sample": "The same-sector state and metro samples of the main specification."},
    asset=NAME,
    paper="Fig. 2b (net-of-tax rows); Extended Data Table 2 (net rows)",
    order=60,
    title="Earnings changes after moves, net of tax",
    controls="Columns (2) and (5) add the state control differences",
    inputs=("j2j_state_flows_samesector", "j2j_metro_flows_samesector", "state_avgtemp",
            "metro_avgtemp", "cbsa_county_crosswalk", "county_panel", "state_area",
            "state_education_annual"),
    notes="Net earnings were computed during panel construction from a TAXSIM schedule "
          "(1,281 income points per state and year, interpolated); no TAXSIM call is made "
          "here.",
)


def _state(basis: str) -> list:
    df = panels.load_state_panel(same_sector=True, earnings=basis)
    return [
        wls_dense(df, ["temp_diff_c"], fe_cols=["year", "dest_sector"],
                  cluster_col="state_pair"),
        wls_dense(df, ["temp_diff_c", *ECON], fe_cols=["year", "dest_sector"],
                  cluster_col="state_pair"),
    ]


def _metro(basis: str) -> list:
    df = panels.load_metro_panel(same_sector=True, earnings=basis)
    return [
        wls_absorbed(df, ["temp_diff_c"], fe_cols=["year", "dest_sector"],
                     cluster_col="metro_pair"),
        wls_absorbed(df, ["temp_diff_c", *ECON], fe_cols=["year", "dest_sector"],
                     cluster_col="metro_pair"),
    ]


def build() -> dict[str, list]:
    """Four models per earnings basis: state (baseline, controls), metro (baseline, controls)."""
    return {basis: _state(basis) + _metro(basis) for basis in BASES}


def results_of(by_basis) -> dict:
    return {basis: {"coefs": [results.coef(m) for m in models],
                    "cells": [results.cell(m) for m in models],
                    "premium": [float(m.moving_premium) for m in models]}
            for basis, models in by_basis.items()}


def main() -> None:
    res = results_of(build())
    results.save(NAME, res)
    for basis in BASES:
        print(f"  {basis:9s} " + "  ".join(f"{c['beta']:+.5f}" for c in res[basis]["coefs"]))


if __name__ == "__main__":
    main()
