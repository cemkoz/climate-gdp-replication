"""The gradient adding job moves with a short nonemployment gap.

The main universe is End-to-End Stable transitions: the worker is employed the full quarter
at both jobs. That discards anyone who took a few weeks off between jobs, who might be the
movers most responsive to climate. This adds LEHD AQHire-S moves -- those with a short
nonemployment gap -- and re-estimates at the state level.

Row 1 is the main same-sector sample. Rows 2 and 3 are both all-mover, and that is forced:
the AQHire-S panel records only the destination sector, so origin-equals-destination cannot
be imposed on it. The like-for-like contrast is therefore rows 2 vs 3; row 1 anchors the
all-mover baseline to the main estimate.

Feeds Extended Data Table 8, panel b.

Saves outputs/estimates/short_gaps.json.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from climatej2j import panels, results
from climatej2j.estimate import wls_absorbed
from climatej2j.exhibit import J2J_BASE, Spec

NAME = "short_gaps"

ROWS = [
    ("Same-sector sample, stable jobs only", dict(same_sector=True, allstable=False)),
    ("All-mover sample, stable jobs only", dict(allstable=False)),
    ("All-mover sample, adding short-gap moves", dict(allstable=True)),
]

SPEC = Spec(
    **{**J2J_BASE,
       "sample": "Row 1 is the same-sector End-to-End Stable state panel of the main "
                 "specification. Rows 2 and 3 are the ALL-MOVER state panels: row 2 the "
                 "End-to-End Stable universe, row 3 adding LEHD AQHire-S short-gap moves. "
                 "Same-sector is not available for row 3 -- the AQHire-S panel carries no "
                 "origin sector -- so the transition-definition contrast is rows 2 vs 3.",
       "standard_errors": "Cluster-robust on the origin-destination state pair"},
    asset=NAME,
    paper="Extended Data Table 8b",
    order=130,
    title="The gradient adding short-gap job moves",
    controls="None",
    inputs=("j2j_state_flows_samesector", "j2j_state_flows_annual",
            "j2j_state_flows_annual_allstable", "state_avgtemp"),
    notes="The AQHire-S panel weights on its own stable-flow count, normalised to EES in "
          "panels.load_state_panel.",
)


def build():
    out = []
    for label, kw in ROWS:
        df = panels.load_state_panel(drop_missing_controls=False, **kw)
        out.append((label, wls_absorbed(df, ["temp_diff_c"], fe_cols=["year", "dest_sector"],
                                        cluster_col="state_pair")))
        del df
    return out


def results_of(rows) -> dict:
    return {"rows": [{"sample": label, **results.cell(f), "nobs": int(f.nobs)}
                     for label, f in rows]}


def main() -> None:
    res = results_of(build())
    results.save(NAME, res)
    for r in res["rows"]:
        print(f"  {r['sample']:40s} beta={r['b']:+.5f} N={r['nobs']:,}")


if __name__ == "__main__":
    main()
