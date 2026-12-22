"""The baseline gradient excluding Alaska and Hawaii.

Alaska and Hawaii sit at the extremes of the climate distribution, and Alaska carries the
largest inbound earnings premium, so the baseline is re-estimated dropping flows that touch
them as destination, as origin, and on either side.

Feeds Extended Data Table 5.

Saves outputs/estimates/alaska_hawaii.json.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from climatej2j import panels, results
from climatej2j.estimate import wls_absorbed
from climatej2j.exhibit import J2J_BASE, Spec

NAME = "alaska_hawaii"
AK_HI = {2, 15}
AK_HI_STR = {"02", "15"}
RESTRICTIONS = [None, "dest", "origin", "either"]

SPEC = Spec(
    **{**J2J_BASE,
       "sample": "The same-sector state and metro samples of the main specification; then "
                 "dropping Alaska and Hawaii as destination, as origin, and on either side."},
    asset=NAME,
    paper="Extended Data Table 5",
    order=95,
    title="The gradient excluding Alaska and Hawaii",
    controls="None",
    inputs=("j2j_state_flows_samesector", "j2j_metro_flows_samesector", "state_avgtemp",
            "metro_avgtemp", "cbsa_county_crosswalk"),
    notes="Fixed effects are absorbed by demeaning, which gives coefficients identical to "
          "the dummy-variable regression.",
)


def _restrict(df, how, origin_col, dest_col, codes):
    if how is None:
        return df
    if how == "dest":
        return df[~df[dest_col].isin(codes)]
    if how == "origin":
        return df[~df[origin_col].isin(codes)]
    return df[~df[origin_col].isin(codes) & ~df[dest_col].isin(codes)]


def build():
    state = panels.load_state_panel(same_sector=True, drop_missing_controls=False)
    metro = panels.load_metro_panel(same_sector=True)

    rows = []
    for how in RESTRICTIONS:
        s = _restrict(state, how, "origin_state", "dest_state", AK_HI)
        m = _restrict(metro, how, "origin_state", "dest_state", AK_HI_STR)
        rows.append((
            wls_absorbed(s, ["temp_diff_c"], fe_cols=["year", "dest_sector"],
                         cluster_col="state_pair"),
            wls_absorbed(m, ["temp_diff_c"], fe_cols=["year", "dest_sector"],
                         cluster_col="metro_pair"),
        ))
    return rows


def results_of(rows) -> list:
    return [{"restriction": how or "none",
             "state": {**results.cell(s), "nobs": int(s.nobs)},
             "metro": {**results.cell(m), "nobs": int(m.nobs)}}
            for how, (s, m) in zip(RESTRICTIONS, rows)]


def main() -> None:
    res = results_of(build())
    results.save(NAME, {"rows": res})
    for r in res:
        print(f"  {r['restriction']:6s} state={r['state']['b']:+.5f} (N={r['state']['nobs']:,}) "
              f"metro={r['metro']['b']:+.5f} (N={r['metro']['nobs']:,})")


if __name__ == "__main__":
    main()
