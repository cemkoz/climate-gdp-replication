"""State climate and GDP: the cross-section of the 48 contiguous states.

Log real GDP per capita on population-weighted mean annual temperature, 2015-2019 averages,
with controls added in two steps. Feeds Fig. 1a (the scatter and fitted line), the
cross-state row of Fig. 2a, and Extended Data Table 1.

Standard errors are HC1. p-values use the t distribution with the regression's residual
degrees of freedom (46 in column 1), which is what Extended Data Table 1's stars report.

Saves outputs/estimates/cross_section.json.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scipy import stats

from climatej2j import crosssection as cs
from climatej2j import results
from climatej2j.exhibit import Spec

NAME = "cross_section"

SPEC = Spec(
    asset=NAME,
    paper="Fig. 1a; Fig. 2a (cross-state GDP); Extended Data Table 1",
    order=10,
    title="U.S. state climate and GDP",
    sample="The 48 contiguous states, each variable averaged over 2015-2019. N = 48.",
    outcome="Log real GDP per capita (BEA SAGDP1 real GDP over SEER population)",
    regressor="Population-weighted mean annual state temperature, degrees Celsius",
    fixed_effects="None",
    standard_errors="HC1",
    weights="Unweighted",
    equation="log y_s = a + b * T_s + X_s' g + e_s",
    controls="(2) log population, population density, bachelor's share (ACS 2015-2019); "
             "(3) adds the urban share (2010 Census) and the working-age (20-64) share",
    inputs=("state_gdp", "county_panel", "state_area", "state_education",
            "state_urbanization", "state_working_age"),
    notes="Temperature enters as a LEVEL here, so the Fahrenheit-to-Celsius conversion "
          "subtracts 32 before dividing by 1.8.",
)


def build():
    df = cs.build()
    return df, cs.run_specs(df)


def results_of(df, models) -> dict:
    columns = []
    for m in models:
        cells = {}
        for k in m.params.index:
            b, se = float(m.params[k]), float(m.bse[k])
            cells[k] = {"b": b, "se": se,
                        "p": float(2 * stats.t.sf(abs(b / se), m.df_resid))}
        columns.append({"cells": cells, "r2": float(m.rsquared), "nobs": int(m.nobs)})
    raw = models[0]
    b, se = float(raw.params["mean_temp"]), float(raw.bse["mean_temp"])
    return {
        "states": df[["abbrev", "mean_temp", "ln_gdppc"]].to_dict("records"),
        "x_mean": float(df["mean_temp"].mean()), "y_mean": float(df["ln_gdppc"].mean()),
        "const": float(raw.params["const"]), "beta": b, "se": se,
        "lo": b - results.Z95 * se, "hi": b + results.Z95 * se, "nobs": int(raw.nobs),
        "columns": columns,
    }


def main() -> None:
    df, models = build()
    res = results_of(df, models)
    results.save(NAME, res)
    for i, c in enumerate(res["columns"], 1):
        t = c["cells"]["mean_temp"]
        print(f"  ({i}) temperature {t['b']:+.4f} ({t['se']:.4f})  R2={c['r2']:.3f}")


if __name__ == "__main__":
    main()
