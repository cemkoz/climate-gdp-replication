r"""Warmth as an amenity: do migration flows tilt toward the warmer place?

The wage gradient reads as an upper bound on the productivity effect only if warmer
destinations are, on net, desirable to the marginal mover. This tests that premise with
migration VOLUME rather than wages, in four specifications:

  (1) destination gravity  -- one observation per destination metro x year; does a warmer
                              metro attract more in-migration, controlling for its size?
  (2) within-pair          -- one observation per directed corridor x year, with
                              metro-pair fixed effects, so identification is within a
                              corridor over time
  (3) within-pair + size   -- adds destination and origin population
  (4) origin + year FE     -- holds the sending metro fixed instead

plus the net-flow statistic: among corridor-years observed in both directions, the net log
flow toward the warmer metro regressed on the log size gap; the intercept is the warmth
pull at equal size (exp(b0) - 1 = "% more movers").

Unweighted OLS throughout -- each cell is one gravity unit, unlike the worker-migrant
weighted wage regressions. Significance is taken from t-statistic cutoffs.

The corridor flow is LEHD's own all-industry corridor total (ind_level = A x A rows), not a
sum of the published sector cells: sector-level noise infusion is bounded below at small
counts, so summed sector cells overstate thin corridors.

UNIT NOTE: column (1)'s regressor is the destination's own temperature LEVEL computed as
Fahrenheit / 1.8, a rescaling rather than a true Celsius conversion ((F - 32) / 1.8). The
offset is absorbed by the intercept and does not change the slope. Columns (2)-(4) use a
temperature DIFFERENCE, where the offset cancels.

Feeds Extended Data Table 7.

Saves outputs/estimates/warmth_amenity.json.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np

import config
from climatej2j import io, results
from climatej2j.estimate import wls_absorbed
from climatej2j.exhibit import Spec

NAME = "warmth_amenity"

# Unweighted, a fixed 40 sweeps, no convergence test.
DEMEAN = dict(weight_col=None, max_iter=40, tol=None)

SPEC = Spec(
    asset=NAME,
    paper="Extended Data Table 7",
    order=110,
    title="Warmth as an amenity",
    sample="LEHD all-industry metro-to-metro corridor totals (ind_level=A x A rows), "
           "2000-2023. Column (1) is destination metro x year; columns (2)-(4) are "
           "directed corridor x year.",
    outcome="Log migration flow -- total in-migration in column (1), the directed "
            "origin-to-destination flow in columns (2)-(4). NOT earnings.",
    regressor="Destination's own mean temperature in column (1); "
              "destination-minus-origin temperature difference in columns (2)-(4)",
    controls="Log destination population; column (3) adds log origin population",
    fixed_effects="Year throughout; metro-pair in (2)-(3); origin metro in (4)",
    standard_errors="Cluster-robust: destination CBSA in column (1), metro-pair otherwise",
    weights="UNWEIGHTED -- each cell is one gravity unit",
    inputs=("j2j_metro_flows_corridor_totals", "metro_avgtemp"),
    notes="Column (1)'s temperature is F/1.8, a rescaling rather than a true Celsius "
          "level; see the module docstring. Significance stars come from t-statistic "
          "cutoffs, not p-values. The net-flow intercept's SE is clustered on the "
          "unordered metro pair.",
)


def load_flows():
    # LEHD's own all-industry corridor totals: already one row per (year, origin, dest).
    fl = io.read_pd("j2j_metro_flows_corridor_totals",
                    usecols=["year", "origin_cbsa", "dest_cbsa", "EES"],
                    dtype={"origin_cbsa": str, "dest_cbsa": str})
    fl = fl[config.in_window(fl["year"])]
    for c in ("origin_cbsa", "dest_cbsa"):
        fl[c] = fl[c].astype(str).str.zfill(5)
    g = fl.groupby(["year", "origin_cbsa", "dest_cbsa"], as_index=False)["EES"].sum()

    t = io.read_pd("metro_avgtemp",
                   usecols=["cbsa_code", "year", "avgtemp", "total_population"],
                   dtype={"cbsa_code": str})
    t["cbsa_code"] = t["cbsa_code"].astype(str).str.zfill(5)
    dt = t.rename(columns={"cbsa_code": "dest_cbsa", "avgtemp": "dest_temp",
                           "total_population": "dest_pop"})
    ot = t.rename(columns={"cbsa_code": "origin_cbsa", "avgtemp": "origin_temp",
                           "total_population": "origin_pop"})
    g = g.merge(dt, on=["dest_cbsa", "year"], how="left") \
         .merge(ot, on=["origin_cbsa", "year"], how="left")

    g = g.dropna(subset=["dest_temp", "origin_temp", "dest_pop", "origin_pop"])
    g = g[(g["EES"] > 0) & (g["dest_pop"] > 0) & (g["origin_pop"] > 0)].copy()

    g["temp_diff_c"] = (g["dest_temp"] - g["origin_temp"]) / 1.8
    g["dest_temp_c"] = g["dest_temp"] / 1.8          # see UNIT NOTE in the docstring
    g["log_flow"] = np.log(g["EES"])
    g["ldpop"] = np.log(g["dest_pop"])
    g["lopop"] = np.log(g["origin_pop"])
    g["pair"] = np.where(
        g["origin_cbsa"] < g["dest_cbsa"],
        g["origin_cbsa"] + "_" + g["dest_cbsa"],
        g["dest_cbsa"] + "_" + g["origin_cbsa"],
    )
    return g


def gravity(g):
    inflow = g.groupby(["dest_cbsa", "year"], as_index=False).agg(inflow=("EES", "sum"))
    inflow = inflow.merge(
        g[["dest_cbsa", "year", "dest_temp_c", "dest_pop"]]
        .drop_duplicates(["dest_cbsa", "year"]),
        on=["dest_cbsa", "year"], how="left",
    )
    inflow["log_inflow"] = np.log(inflow["inflow"])
    inflow["ldpop"] = np.log(inflow["dest_pop"])

    return [
        wls_absorbed(inflow, ["dest_temp_c", "ldpop"], fe_cols=["year"],
                     cluster_col="dest_cbsa", outcome="log_inflow", **DEMEAN),
        wls_absorbed(g, ["temp_diff_c"], fe_cols=["pair", "year"],
                     cluster_col="pair", outcome="log_flow", **DEMEAN),
        wls_absorbed(g, ["temp_diff_c", "ldpop", "lopop"], fe_cols=["pair", "year"],
                     cluster_col="pair", outcome="log_flow", **DEMEAN),
        wls_absorbed(g, ["temp_diff_c", "ldpop"], fe_cols=["origin_cbsa", "year"],
                     cluster_col="pair", outcome="log_flow", **DEMEAN),
    ]


def netflow_at_equal_size(g) -> dict:
    """Among corridor-years observed in both directions, regress the net log flow toward
    the warmer metro on the log size gap. The intercept is the warmth pull at equal size;
    its SE is CR1 by unordered metro pair, with the paper's finite-sample correction."""
    g = g.assign(dir=g["origin_cbsa"] + "->" + g["dest_cbsa"],
                 rev=g["dest_cbsa"] + "->" + g["origin_cbsa"])
    m = g.merge(g[["year", "dir", "EES", "dest_pop"]].rename(
        columns={"dir": "rev", "EES": "EES_rev", "dest_pop": "pop_rev"}),
        on=["year", "rev"], how="inner")
    w = m[m["temp_diff_c"] > 0]
    y = np.log(w["EES"].to_numpy()) - np.log(w["EES_rev"].to_numpy())
    Xm = np.column_stack([np.ones(len(w)),
                          np.log(w["dest_pop"].to_numpy()) - np.log(w["pop_rev"].to_numpy())])
    XtXi = np.linalg.inv(Xm.T @ Xm)
    b = XtXi @ Xm.T @ y
    e = y - Xm @ b
    n, k = Xm.shape
    _, inv = np.unique(w["pair"].to_numpy(), return_inverse=True)
    G = inv.max() + 1
    S = np.zeros((G, k))
    np.add.at(S, inv, Xm * e[:, None])
    V = XtXi @ (S.T @ S) @ XtXi * G / (G - 1) * (n - 1) / (n - k)
    return {"b0": float(b[0]), "se": float(np.sqrt(V[0, 0])), "n": int(n),
            "pct_more_movers": float(100 * (np.exp(b[0]) - 1)),
            "raw_share_warmer_wins": float((y > 0).mean())}


def build():
    g = load_flows()
    return gravity(g), netflow_at_equal_size(g)


def results_of(models, netflow) -> dict:
    def bse(m, var):
        if var not in m.params.index:
            return None
        return {"b": float(m.params[var]), "se": float(m.cluster_bse[var])}

    cols = [{"temp": bse(m, "dest_temp_c" if i == 0 else results.X),
             "ldpop": bse(m, "ldpop"), "lopop": bse(m, "lopop"),
             "nobs": int(m.nobs), "clusters": int(m.n_clusters)}
            for i, m in enumerate(models)]
    return {"columns": cols, "netflow": netflow}


def main() -> None:
    res = results_of(*build())
    results.save(NAME, res)
    for i, c in enumerate(res["columns"], start=1):
        print(f"  ({i}) temp={c['temp']['b']:+.4f} ({c['temp']['se']:.4f}) "
              f"N={c['nobs']:,} clusters={c['clusters']:,}")
    nf = res["netflow"]
    print(f"  net flow: warmer member receives e^{nf['b0']:.3f}-1 = "
          f"{nf['pct_more_movers']:.1f}% more movers at equal size (SE {nf['se']:.4f}, "
          f"n={nf['n']:,}); warmer metro wins {100 * nf['raw_share_warmer_wins']:.1f}% "
          f"of corridor-years uncontrolled")


if __name__ == "__main__":
    main()
