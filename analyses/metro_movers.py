"""Earnings changes of workers who move between metropolitan areas.

The main specification on same-sector moves between CBSAs, in the same three columns as the
state analysis: (1) baseline; (2) adding the state controls, mapped to CBSAs; (3) adding
origin and destination CBSA fixed effects instead. Also bins the earnings change on the
temperature difference.

Feeds Figs. 2a-b (metro points), Extended Data Table 2 columns (4)-(6), and Extended Data
Fig. 1 (bins and slope).

Saves outputs/estimates/metro_movers.json.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from climatej2j import panels, results
from climatej2j.estimate import wls_absorbed
from climatej2j.exhibit import J2J_BASE, Spec

from analyses.state_movers import ECON, binned_scatter, results_of

NAME = "metro_movers"

SPEC = Spec(
    **{**J2J_BASE,
       "sample": J2J_BASE["sample"].replace("interstate", "metro-to-metro")
                 + " CBSAs rather than states; same-sector moves only. Moves to or from "
                   "LEHD's nonmetropolitan balance-of-state areas are excluded, since they "
                   "have no metropolitan temperature. N = 5,100,136 cells.",
       "standard_errors": "Cluster-robust on the origin-destination CBSA pair (138,229)"},
    asset=NAME,
    paper="Figs. 2a-b; Extended Data Table 2, columns (4)-(6); Extended Data Fig. 1",
    order=30,
    title="Earnings changes after moves between metropolitan areas",
    controls="(2) adds the state controls of the states the two CBSAs are assigned to (the "
             "first state in each CBSA's title), measured in the year of the move; (3) adds "
             "origin and destination CBSA fixed effects instead",
    inputs=("j2j_metro_flows_samesector", "metro_avgtemp", "cbsa_county_crosswalk",
            "county_panel", "state_area", "state_education_annual"),
    notes="Fixed effects are absorbed by iterated weighted demeaning (the panel is ~5m "
          "rows), but R^2 is reported as a total R^2.",
)


def build():
    """The three models and the binned scatter, from one load of the panel."""
    df = panels.load_metro_panel(same_sector=True)
    specs = [
        (["temp_diff_c"], ["year", "dest_sector"]),
        (["temp_diff_c", *ECON], ["year", "dest_sector"]),
        (["temp_diff_c"], ["year", "dest_sector", "origin_cbsa", "dest_cbsa"]),
    ]
    models = [
        wls_absorbed(df, regressors, fe_cols=fe, cluster_col="metro_pair")
        for regressors, fe in specs
    ]
    return models, binned_scatter(df)


def main() -> None:
    res = results_of(*build())
    results.save(NAME, res)
    for i, c in enumerate(res["coefs"], 1):
        print(f"  ({i}) beta={c['beta']:+.5f} se={c['se']:.5f} N={c['nobs']:,}")


if __name__ == "__main__":
    main()
