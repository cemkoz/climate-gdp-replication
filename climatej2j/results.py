"""Estimates as data: what each analysis saves and the exhibits read.

Every file in ``analyses/`` estimates one thing and saves it with ``save()`` to
``outputs/estimates/<name>.json``; the scripts in ``exhibits/`` read them back with
``load()`` to draw the figures and fill the Extended Data tables. Keeping the two apart means
each analysis runs in its own process (so its panels are freed when it ends) and an exhibit
can be redrawn without re-estimating anything.

The helpers below reduce a fitted model to the numbers an exhibit prints.
"""

from __future__ import annotations

import json

import config

Z95 = 1.959963984540054
X = "temp_diff_c"


def cell(m, var: str = X) -> dict | None:
    """Coefficient, cluster-robust SE and p-value; None if the model omits the variable."""
    if m is None or var not in m.params.index:
        return None
    return {"b": float(m.params[var]), "se": float(m.cluster_bse[var]),
            "p": float(m.cluster_pvalues[var])}


def coef(m, var: str = X) -> dict:
    """``cell`` plus the 95% interval and the sample, as the figures plot them."""
    b, se = float(m.params[var]), float(m.cluster_bse[var])
    return {"beta": b, "se": se, "lo": b - Z95 * se, "hi": b + Z95 * se,
            "nobs": int(m.nobs), "clusters": int(m.n_clusters),
            "premium": float(m.moving_premium)}


def fit(m) -> dict:
    return {"nobs": int(m.nobs), "clusters": int(m.n_clusters), "r2": float(m.rsquared),
            "premium": float(m.moving_premium)}


def save(name: str, data: dict) -> None:
    config.OUT_ESTIMATES.mkdir(parents=True, exist_ok=True)
    path = config.OUT_ESTIMATES / f"{name}.json"
    path.write_text(json.dumps(data, indent=1))
    print(f"wrote {path}")


def load(name: str) -> dict:
    path = config.OUT_ESTIMATES / f"{name}.json"
    if not path.exists():
        raise SystemExit(f"{path} not found -- run analyses/{name}.py (or run_all.py) first")
    return json.loads(path.read_text())
