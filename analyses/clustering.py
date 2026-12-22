"""The baseline and controls gradients under alternative standard errors.

Re-computes the standard error of the temperature coefficient, at state and metro level,
under eight covariance estimators: HC1; clustered by origin-destination pair (the baseline);
by origin-year; by destination-year; by origin; by destination; and three-way by pair,
origin-year and destination-year (Cameron-Gelbach-Miller). The point estimate is the same
in every column.

Feeds Extended Data Table 6.

Saves outputs/estimates/clustering.json.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from climatej2j import panels, results
from climatej2j.estimate import alternative_ses
from climatej2j.exhibit import J2J_BASE, Spec

NAME = "clustering"
ECON = ["ln_pop_diff", "pop_density_diff", "pct_bachelors_diff"]
ROWS = [("baseline", ["temp_diff_c"]), ("controls", ["temp_diff_c", *ECON])]
BLOCKS = [
    ("state", panels.load_state_panel, "origin_state", "dest_state"),
    ("metro", panels.load_metro_panel, "origin_cbsa", "dest_cbsa"),
]

SPEC = Spec(
    **{**J2J_BASE,
       "sample": "The same-sector state and metro samples of the main specification.",
       "standard_errors": "HC1; and clustered by OD pair, origin-year, destination-year, "
                          "origin, destination, and three-way (pair, origin-year, "
                          "destination-year)"},
    asset=NAME,
    paper="Extended Data Table 6",
    order=100,
    title="Alternative standard-error clusterings",
    controls="The second row of each block adds the state control differences",
    inputs=("j2j_state_flows_samesector", "j2j_metro_flows_samesector", "state_avgtemp",
            "metro_avgtemp", "cbsa_county_crosswalk", "county_panel", "state_area",
            "state_education_annual"),
    notes="Demeaning runs to 100 sweeps / 1e-10 here, tighter than the default.",
)


def build():
    out = []
    for block, loader, origin_col, dest_col in BLOCKS:
        df = loader(same_sector=True)
        out.append((block, [
            alternative_ses(df, regressors, fe_cols=["year", "dest_sector"],
                            origin_col=origin_col, dest_col=dest_col)
            for _, regressors in ROWS
        ]))
        del df
    return out


def results_of(blocks) -> dict:
    return {block: [{k: (float(v) if isinstance(v, float) else v) for k, v in r.items()}
                    for r in rows] for block, rows in blocks}


def main() -> None:
    res = results_of(build())
    results.save(NAME, res)
    for block, rows in res.items():
        for (label, _), r in zip(ROWS, rows):
            print(f"  {block:5s} {label:8s} beta={r['beta']:+.5f} od={r['od']:.5f} "
                  f"multiway={r['multiway']:.5f}")


if __name__ == "__main__":
    main()
