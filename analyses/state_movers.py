"""Earnings changes of workers who move between states.

The main specification on same-sector state-to-state moves, in three columns: (1) the
baseline with year and sector fixed effects; (2) adding destination-minus-origin differences
in the state controls; (3) adding origin and destination state fixed effects instead, which
leaves only year-to-year weather variation. Also bins the earnings change on the temperature
difference for the binned scatter.

Feeds Fig. 1b (bins and slope), Figs. 2a-b (state points), and Extended Data Table 2
columns (1)-(3).

Saves outputs/estimates/state_movers.json.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np

from climatej2j import figures, panels, results
from climatej2j.estimate import wls_dense
from climatej2j.exhibit import J2J_BASE, Spec

NAME = "state_movers"
ECON = ["ln_pop_diff", "pop_density_diff", "pct_bachelors_diff"]

SPEC = Spec(
    **{**J2J_BASE,
       "sample": J2J_BASE["sample"] + " Same-sector moves only (origin sector = destination "
                 "sector). All 50 states and DC. N = 688,219 cells.",
       "standard_errors": "Cluster-robust on the origin-destination state pair (2,550)"},
    asset=NAME,
    paper="Fig. 1b; Figs. 2a-b; Extended Data Table 2, columns (1)-(3)",
    order=20,
    title="Earnings changes after moves between states",
    controls="(2) adds destination-minus-origin differences in log population, population "
             "density and bachelor's share, each measured in the year of the move; (3) adds "
             "origin and destination state fixed effects instead",
    inputs=("j2j_state_flows_samesector", "state_avgtemp", "county_panel", "state_area",
            "state_education_annual"),
    notes="Fixed effects enter as explicit dummy columns, so R^2 is a total R^2. The "
          "binned scatter uses 25 equal-width bins of the temperature difference, each "
          "point the mover-weighted mean of both variables.",
)


def build():
    """The three models and the binned scatter, from one load of the panel."""
    df = panels.load_state_panel(same_sector=True)
    specs = [
        (["temp_diff_c"], ["year", "dest_sector"]),
        (["temp_diff_c", *ECON], ["year", "dest_sector"]),
        (["temp_diff_c"], ["year", "dest_sector", "origin_state", "dest_state"]),
    ]
    models = [
        wls_dense(df, regressors, fe_cols=fe, cluster_col="state_pair")
        for regressors, fe in specs
    ]
    return models, binned_scatter(df)


def binned_scatter(df) -> dict:
    b = figures.binned(df, "temp_diff_c", "earnings_change", "EES", bins=25)
    return {
        "bins": [{"x": float(r["temp_diff_c"]), "y": float(r["earnings_change"]),
                  "n": float(r["n"])} for _, r in b.iterrows()],
        "x_mean": float(np.average(df["temp_diff_c"], weights=df["EES"])),
        "y_mean": float(np.average(df["earnings_change"], weights=df["EES"])),
    }


def results_of(models, binned) -> dict:
    return {
        "coefs": [results.coef(m) for m in models],
        "cells": [results.cell(m) for m in models],
        "controls": {v: [results.cell(m, v) for m in models] for v in ECON},
        "fit": [results.fit(m) for m in models],
        "binned": binned,
    }


def main() -> None:
    res = results_of(*build())
    results.save(NAME, res)
    for i, c in enumerate(res["coefs"], 1):
        print(f"  ({i}) beta={c['beta']:+.5f} se={c['se']:.5f} N={c['nobs']:,}")


if __name__ == "__main__":
    main()
