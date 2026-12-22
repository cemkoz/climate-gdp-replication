"""The gradient measured by heat and cold exposure instead of mean temperature.

Replaces the destination-minus-origin difference in mean annual temperature with the
difference in cooling degree days, heating degree days (base 65 F) and days with maximum
temperature above 30 C, all built from NOAA nClimGrid-Daily county data and
population-weighted identically, plus the daily series' own mean temperature for
comparison. Each coefficient is also scaled by the within-sample standard deviation of its
regressor, so the rows can be read across. nClimGrid-Daily covers the contiguous states
only, so Alaska and Hawaii are excluded.

Feeds Extended Data Table 3.

Saves outputs/estimates/heat_exposure.json.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np

from climatej2j import climate, panels, results
from climatej2j.estimate import wls_absorbed
from climatej2j.exhibit import J2J_BASE, Spec

NAME = "heat_exposure"
# Demeaning tolerance used for this analysis (tighter than the default 50 sweeps / 1e-9).
DEMEAN = dict(max_iter=80, tol=1e-11, zero_guard="maximum")
MEASURES = ["temp_c", "cdd", "hdd", "hot30"]
AK_HI_INT = {2, 15}
AK_HI_STR = {"02", "15"}

SPEC = Spec(
    **{**J2J_BASE,
       "sample": "Same-sector state and metro moves within the contiguous states (Alaska "
                 "and Hawaii excluded), 2000-2023, with every daily measure observed. "
                 "N = 658,445 state cells and 4,890,217 metro cells.",
       "regressor": "Destination-minus-origin mean temperature (C), cooling degree days, "
                    "heating degree days (base 65 F) and days with Tmax > 30 C, each in "
                    "turn"},
    asset=NAME,
    paper="Extended Data Table 3",
    order=40,
    title="The gradient by heat- and cold-exposure measures",
    controls="None",
    inputs=("j2j_state_flows_samesector", "j2j_metro_flows_samesector",
            "state_climate_daily", "metro_climate_daily", "cbsa_county_crosswalk"),
    notes="Built from NOAA nClimGrid-Daily county area averages, not the monthly nClimDiv "
          "series used elsewhere. 'Per SD' multiplies each coefficient by the "
          "mover-weighted standard deviation of its own regressor.",
)


def _panel(level: str):
    if level == "state":
        df = panels.load_state_panel(
            same_sector=True, drop_missing_controls=False,
            climate_variant="nclimgrid_daily",
        )
        df = df[~df["origin_state"].isin(AK_HI_INT) & ~df["dest_state"].isin(AK_HI_INT)]
        df = climate.attach_daily_diffs(df, "state", "origin_state", "dest_state")
        cluster = "state_pair"
    else:
        df = panels.load_metro_panel(
            same_sector=True, climate_source="nclimgrid_daily"
        )
        df = df[~df["origin_state"].isin(AK_HI_STR) & ~df["dest_state"].isin(AK_HI_STR)]
        df = climate.attach_daily_diffs(df, "metro", "origin_cbsa", "dest_cbsa")
        cluster = "metro_pair"

    cols = [f"{k}_diff" for k in MEASURES]
    return df.dropna(subset=cols), cluster


def build() -> dict[str, list[tuple]]:
    out: dict[str, list[tuple]] = {}
    for level in ("state", "metro"):
        df, cluster = _panel(level)
        rows = []
        for key in MEASURES:
            var = f"{key}_diff"
            fit = wls_absorbed(
                df, [var], fe_cols=["year", "dest_sector"],
                cluster_col=cluster, **DEMEAN,
            )
            # Weighted SD of the regressor, matching the weighting of the regression.
            w = df["EES"].to_numpy(float)
            x = df[var].to_numpy(float)
            mean = np.average(x, weights=w)
            sd = float(np.sqrt(np.average((x - mean) ** 2, weights=w)))
            rows.append((fit, sd, var))
        out[level] = rows
        del df          # free the state panel before the metro one loads
    return out


def results_of(res) -> dict:
    return {level: [{**results.cell(fit, var), "sd": float(sd), "nobs": int(fit.nobs)}
                    for fit, sd, var in rows] for level, rows in res.items()}


def main() -> None:
    res = results_of(build())
    results.save(NAME, res)
    for level, rows in res.items():
        for key, r in zip(MEASURES, rows):
            print(f"  {level:6s} {key:7s} beta={r['b']:+.7f} per SD={r['b'] * r['sd']:+.4f} "
                  f"N={r['nobs']:,}")


if __name__ == "__main__":
    main()
