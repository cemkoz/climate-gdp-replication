"""Binned means for the paper's binned scatters (Fig. 1b, Extended Data Fig. 1).

Drawing happens in ``exhibits/figures.py``; this only reduces a flow panel to the points it
plots.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def binned(
    df: pd.DataFrame,
    x: str,
    y: str,
    weight: str = "EES",
    bins: int = 25,
) -> pd.DataFrame:
    """Weighted binned means of ``y`` against ``x``.

    Each bin reports the weight-weighted mean of both variables and the total weight, so
    the marker area can encode how many worker-migrants sit behind each point.
    """
    d = df[[x, y, weight]].dropna().copy()
    d["_bin"] = pd.cut(d[x], bins=bins)
    out = (
        d.groupby("_bin", observed=True)
        .apply(
            lambda g: pd.Series({
                x: np.average(g[x], weights=g[weight]),
                y: np.average(g[y], weights=g[weight]),
                "n": g[weight].sum(),
            }),
            include_groups=False,
        )
        .dropna()
    )
    return out
