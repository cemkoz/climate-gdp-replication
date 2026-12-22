"""The baseline gradient on samples trimmed by the size of the temperature change.

Re-estimates the baseline specification, at state and metro level, keeping only moves whose
absolute destination-minus-origin temperature difference is at most 5, 10, 15 or 20 C, and
reports the share of movers each cap keeps.

Feeds Extended Data Table 4.

Saves outputs/estimates/trimming.json.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from climatej2j import panels, results
from climatej2j.estimate import wls_absorbed
from climatej2j.exhibit import J2J_BASE, Spec

NAME = "trimming"
CAPS = [5, 10, 15, 20, None]

SPEC = Spec(
    **{**J2J_BASE,
       "sample": "The same-sector state and metro samples of the main specification, "
                 "restricted to |temperature difference| <= 5, 10, 15 and 20 C; the last "
                 "row applies no cap."},
    asset=NAME,
    paper="Extended Data Table 4",
    order=90,
    title="The gradient on the trimmed sample",
    controls="None",
    inputs=("j2j_state_flows_samesector", "j2j_metro_flows_samesector", "state_avgtemp",
            "metro_avgtemp", "cbsa_county_crosswalk"),
    notes="'% kept' is the share of the full sample's movers (EES) that survives the cap.",
)


def _fit(df, cluster):
    return wls_absorbed(df, ["temp_diff_c"], fe_cols=["year", "dest_sector"],
                        cluster_col=cluster)


def build():
    state = panels.load_state_panel(same_sector=True, drop_missing_controls=False)
    metro = panels.load_metro_panel(same_sector=True)

    totals = {"state": state["EES"].sum(), "metro": metro["EES"].sum()}
    rows = []
    for cap in CAPS:
        out = []
        for name, df, cluster in (("state", state, "state_pair"),
                                  ("metro", metro, "metro_pair")):
            sub = df if cap is None else df[df["temp_diff_c"].abs() <= cap]
            kept = 100.0 * sub["EES"].sum() / totals[name]
            out.append((kept, _fit(sub, cluster)))
        rows.append(out)
    return rows


def results_of(rows) -> list:
    return [{"cap": cap,
             "state": {"kept": float(ks), **results.cell(fs)},
             "metro": {"kept": float(km), **results.cell(fm)}}
            for cap, ((ks, fs), (km, fm)) in zip(CAPS, rows)]


def main() -> None:
    res = results_of(build())
    results.save(NAME, {"rows": res})
    for r in res:
        print(f"  cap={r['cap']}: state {r['state']['b']:+.6f} ({r['state']['kept']:.1f}%) "
              f"metro {r['metro']['b']:+.6f} ({r['metro']['kept']:.1f}%)")


if __name__ == "__main__":
    main()
