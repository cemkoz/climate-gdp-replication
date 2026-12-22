"""The gradient on samples that add sector-switching movers.

Shows the gradient is stable once the sample broadens beyond same-sector moves, at both
geographic levels. Three rows, most restricted first, each estimated with and without the
state control differences:

  Same-sector + sector FE  same-sector panel with the common-sector fixed effect
                           (the main samples; reproduces the first two specifications)
  Destination-sector FE    all-mover panel, destination NAICS sector fixed effect
  No sector FE             all-mover panel, no sector fixed effect

Columns (1)-(2) are the state tier and (3)-(4) the metro tier.

Feeds Extended Data Table 8, panel a.

Saves outputs/estimates/sector_switchers.json.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from climatej2j import panels, results
from climatej2j.estimate import wls_absorbed, wls_dense
from climatej2j.exhibit import J2J_BASE, Spec

NAME = "sector_switchers"
ECON = ["ln_pop_diff", "pop_density_diff", "pct_bachelors_diff"]

# Ordered from the most restricted sample to the least. Row 1 is the main sample.
ROWS = [
    ("Same-sector + sector FE", ["year", "dest_sector"], True),
    ("Destination-sector FE", ["year", "dest_sector"], False),
    ("No sector FE", ["year"], False),
]

SPEC = Spec(
    **{**J2J_BASE,
       "sample": "Three samples compared at each geographic level, ordered from most to "
                 "least restricted: the same-sector panel with the common-sector fixed "
                 "effect (the main samples), the all-mover panel with a destination-sector "
                 "fixed effect, and the all-mover panel without a sector fixed effect. "
                 "Columns (1)-(2) are states, columns (3)-(4) metropolitan areas.",
       "fixed_effects": "Year throughout; destination or common sector as indicated by "
                        "the row",
       "standard_errors": "Cluster-robust on the origin-destination pair -- state pair in "
                          "columns (1)-(2), metro pair in columns (3)-(4)"},
    asset=NAME,
    paper="Extended Data Table 8a",
    order=120,
    title="The gradient adding sector-switching movers",
    controls="Columns (2) and (4) add the state control differences; at the metro level "
             "these are state-level controls mapped to CBSAs through the county crosswalk",
    inputs=("j2j_state_flows_annual", "j2j_state_flows_samesector",
            "j2j_metro_flows_annual", "j2j_metro_flows_samesector",
            "state_avgtemp", "metro_avgtemp", "cbsa_county_crosswalk",
            "county_panel", "state_area", "state_education_annual"),
    notes="The state tier builds its fixed effects as explicit dummies and the metro tier "
          "absorbs them by demeaning, as in the main specifications.",
)


def _pair(df, fe_cols, fit, cluster_col):
    return [
        fit(df, ["temp_diff_c"], fe_cols=fe_cols, cluster_col=cluster_col),
        fit(df, ["temp_diff_c", *ECON], fe_cols=fe_cols, cluster_col=cluster_col),
    ]


def build() -> list[tuple[str, list]]:
    # One panel in memory at a time: the all-mover metro panel alone is ~11m rows.
    fits: dict[tuple[str, bool], dict[str, list]] = {}
    for tier, loader, fit, cluster in (
            ("state", panels.load_state_panel, wls_dense, "state_pair"),
            ("metro", panels.load_metro_panel, wls_absorbed, "metro_pair")):
        for same in (False, True):
            df = loader(same_sector=same)
            fits[tier, same] = {label: _pair(df, fe_cols, fit, cluster)
                                for label, fe_cols, s in ROWS if s == same}
            del df
    return [(label, fits["state", same][label] + fits["metro", same][label])
            for label, _, same in ROWS]


def results_of(rows) -> dict:
    return {"rows": [{"sample": label, "cells": [results.cell(m) for m in models]}
                     for label, models in rows]}


def main() -> None:
    res = results_of(build())
    results.save(NAME, res)
    for r in res["rows"]:
        print(f"  {r['sample']:26s} " + ", ".join(f"{c['b']:+.5f}" for c in r["cells"]))


if __name__ == "__main__":
    main()
