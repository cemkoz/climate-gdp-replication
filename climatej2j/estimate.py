"""The paper's estimator, in one place.

Every analysis calls one of two regression paths, because the two tiers genuinely differ:

  ``wls_dense``    builds explicit FE dummy columns. Used by the state tier.
  ``wls_absorbed`` absorbs FE by iterated weighted demeaning. Used by the metro tier, whose
                   panel has ~5 million cells, and by the robustness analyses.

BOTH report a TOTAL R^2, so the two tiers are comparable. The within figure is still
available on the absorbed path as ``rsquared_within_only``.

Three analyses run the demeaning differently from the default (50 sweeps, tolerance 1e-9),
and say so where they call it:

  * clustering (Extended Data Table 6) demeans to ``max_iter=100, tol=1e-10``;
  * heat_exposure (Extended Data Table 3) to ``max_iter=80, tol=1e-11``, guarding the
    division with ``maximum(w, 1e-12)`` rather than ``where(w > 0)``;
  * warmth_amenity (Extended Data Table 7) is **unweighted** and uses a fixed 40 sweeps
    with no convergence test -- ``weight_col=None, max_iter=40, tol=None``.

``cluster_col=None`` gives HC1 standard errors; ``alternative_ses`` uses it to report HC1 as
one comparison among its covariance estimators.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import erfc, sqrt

import numpy as np
import pandas as pd


@dataclass
class WLSResult:
    params: pd.Series
    cluster_bse: pd.Series
    cluster_pvalues: pd.Series
    nobs: int
    n_clusters: int
    rsquared: float
    moving_premium: float
    rsquared_is_within: bool = False
    # The within R^2, kept alongside the total for the absorbed path. Reported nowhere in
    # the paper, but retained because it is the natural diagnostic for a demeaned fit.
    rsquared_within_only: float | None = None

    @property
    def rsquared_within(self) -> float | None:
        return self.rsquared_within_only


def weighted_demean(
    values: np.ndarray,
    ids_matrix: np.ndarray,
    weights: np.ndarray | None,
    max_iter: int = 50,
    tol: float | None = 1e-9,
    zero_guard: str = "where",
) -> np.ndarray:
    """Absorb fixed effects by iterated (weighted) alternating projections.

    ``weights=None`` gives the unweighted variant used by the warmth-preference table.
    ``tol=None`` disables the convergence test, running exactly ``max_iter`` sweeps.
    ``zero_guard`` selects how empty groups are handled: ``"where"`` (the common path)
    or ``"maximum"`` (the extremes-daily variant).
    """
    out = values.astype(float).copy()
    if out.ndim == 1:
        out = out.reshape(-1, 1)

    n = out.shape[0]
    w = np.ones(n, dtype=float) if weights is None else np.asarray(weights, dtype=float)

    for _ in range(max_iter):
        max_change = 0.0
        for j in range(ids_matrix.shape[1]):
            ids_j = ids_matrix[:, j]
            n_groups = int(ids_j.max()) + 1
            group_w_totals = np.bincount(ids_j, weights=w, minlength=n_groups)
            for col in range(out.shape[1]):
                col_vals = out[:, col]
                group_w_sums = np.bincount(
                    ids_j, weights=col_vals * w, minlength=n_groups
                )
                with np.errstate(invalid="ignore", divide="ignore"):
                    if zero_guard == "maximum":
                        group_means = group_w_sums / np.maximum(group_w_totals, 1e-12)
                    else:
                        group_means = np.where(
                            group_w_totals > 0, group_w_sums / group_w_totals, 0.0
                        )
                new_col = col_vals - group_means[ids_j]
                change = float(np.max(np.abs(new_col - col_vals)))
                if change > max_change:
                    max_change = change
                out[:, col] = new_col
        if tol is not None and max_change < tol:
            break
    return out


def _sandwich(
    y: np.ndarray,
    X: np.ndarray,
    w: np.ndarray,
    clusters: np.ndarray | None,
) -> tuple[np.ndarray, np.ndarray, int, float]:
    """Return (beta, se, n_clusters, rsquared). ``clusters=None`` gives HC1."""
    xtwx = X.T @ (X * w[:, None])
    xtwy = X.T @ (w * y)
    xtwx_inv = np.linalg.pinv(xtwx)
    beta = xtwx_inv @ xtwy

    resid = y - X @ beta
    ssr = float(np.sum(w * resid**2))
    tss = float(np.sum(w * (y - np.average(y, weights=w)) ** 2))
    rsquared = 1.0 - ssr / tss if tss > 0 else np.nan

    nobs, k = X.shape
    weighted_resid = w * resid

    if clusters is None:
        # HC1: each observation is its own cluster.
        meat = (X * (weighted_resid**2)[:, None]).T @ X
        correction = nobs / (nobs - k)
        n_clusters = nobs
    else:
        cluster_ids, _ = pd.factorize(clusters, sort=True)
        n_clusters = int(cluster_ids.max() + 1)
        score_by_cluster = np.empty((n_clusters, k), dtype=float)
        for j in range(k):
            score_by_cluster[:, j] = np.bincount(
                cluster_ids, weights=X[:, j] * weighted_resid, minlength=n_clusters
            )
        meat = score_by_cluster.T @ score_by_cluster
        correction = (n_clusters / (n_clusters - 1)) * ((nobs - 1) / (nobs - k))

    cov = correction * xtwx_inv @ meat @ xtwx_inv
    se = np.sqrt(np.clip(np.diag(cov), 0, np.inf))
    return beta, se, n_clusters, rsquared


def _pvalues(beta: np.ndarray, se: np.ndarray) -> np.ndarray:
    z = np.divide(beta, se, out=np.full_like(beta, np.nan), where=se > 0)
    return np.array(
        [erfc(abs(v) / sqrt(2)) if np.isfinite(v) else np.nan for v in z]
    )


def alternative_ses(
    df: pd.DataFrame,
    regressors: list[str],
    fe_cols: list[str],
    origin_col: str,
    dest_col: str,
    weight_col: str = "EES",
    outcome: str = "earnings_change",
    year_col: str = "year",
    max_iter: int = 100,
    tol: float = 1e-10,
) -> dict[str, float]:
    """One coefficient, eight covariance estimators.

    The point estimate never changes; only the variance does. Reports HC1, clustering on
    the origin-destination corridor, on origin-year, on destination-year, on the origin
    geography and the destination geography pooling all years, and the three-way
    Cameron-Gelbach-Miller combination.

    The two geography-level estimators are the conservative end of the range. Clustering
    on origin-year assumes a state's flows are independent across years; clustering on the
    origin alone drops that, allowing arbitrary serial correlation over the whole 2000-2023
    window. Since the climate component of ``temp_diff_c`` is nearly constant within a
    geography over time, this is the Bertrand-Duflo-Mullainathan (2004) case -- persistent
    regressor, persistent errors -- and it is where the standard error is largest.

    For CGM with these three dimensions every pairwise intersection collapses to
    origin-destination-year, and the triple intersection is the same set, so
    inclusion-exclusion reduces to ``V_od + V_oy + V_dy - 2 * V_ody``.

    Note the tighter demeaning tolerance (100 sweeps, 1e-10) than the default (50, 1e-9);
    it makes these estimates very slightly tighter than their counterparts elsewhere.
    """
    needed = [outcome, weight_col, year_col, origin_col, dest_col, *regressors, *fe_cols]
    sub = df.dropna(subset=needed).copy()
    sub = sub[sub[weight_col] > 0].copy()

    w = sub[weight_col].to_numpy(dtype=float)
    y = sub[outcome].to_numpy(dtype=float)
    X = sub[regressors].to_numpy(dtype=float)

    if fe_cols:
        ids = np.column_stack(
            [pd.factorize(sub[c].astype("string"), sort=True)[0] for c in fe_cols]
        )
        stacked = weighted_demean(
            np.column_stack([y, X]), ids, w, max_iter=max_iter, tol=tol
        )
    else:
        stacked = np.column_stack([y, X]).astype(float)
        stacked -= np.average(stacked, weights=w, axis=0)
    y_r, X_r = stacked[:, 0], stacked[:, 1:]

    xtwx = X_r.T @ (X_r * w[:, None])
    bread = np.linalg.pinv(xtwx)
    beta = bread @ (X_r.T @ (w * y_r))
    resid = y_r - X_r @ beta
    nobs, k = X_r.shape

    origin = pd.factorize(sub[origin_col].astype("string"), sort=True)[0]
    dest = pd.factorize(sub[dest_col].astype("string"), sort=True)[0]
    years = pd.factorize(sub[year_col], sort=True)[0]
    od = pd.factorize(pd.MultiIndex.from_arrays([origin, dest]), sort=True)[0]
    n_years = int(years.max()) + 1

    def _cluster_cov(codes: np.ndarray) -> np.ndarray:
        codes = codes.astype(np.int64)
        g = int(codes.max()) + 1
        scores = np.empty((g, k), dtype=float)
        wr = w * resid
        for j in range(k):
            scores[:, j] = np.bincount(codes, weights=X_r[:, j] * wr, minlength=g)
        meat = scores.T @ scores
        return (g / (g - 1)) * ((nobs - 1) / (nobs - k)) * bread @ meat @ bread

    ws = X_r * (w * resid)[:, None]
    cov_hc1 = (nobs / (nobs - k)) * bread @ (ws.T @ ws) @ bread
    cov_od = _cluster_cov(od)
    cov_oy = _cluster_cov(origin.astype(np.int64) * n_years + years)
    cov_dy = _cluster_cov(dest.astype(np.int64) * n_years + years)
    cov_ody = _cluster_cov(od.astype(np.int64) * n_years + years)
    cov_multi = cov_od + cov_oy + cov_dy - 2 * cov_ody
    cov_o = _cluster_cov(origin)
    cov_d = _cluster_cov(dest)

    def se(cov: np.ndarray) -> float:
        v = cov[0, 0]
        return float(np.sqrt(v)) if v >= 0 else float("nan")

    return {
        "beta": float(beta[0]),
        "hc1": se(cov_hc1),
        "od": se(cov_od),
        "origin_year": se(cov_oy),
        "dest_year": se(cov_dy),
        "origin_geo": se(cov_o),
        "dest_geo": se(cov_d),
        "multiway": se(cov_multi),
        "nobs": nobs,
        "n_od": int(od.max()) + 1,
        "n_origin": int(origin.max()) + 1,
        "n_dest": int(dest.max()) + 1,
    }


def wls_dense(
    df: pd.DataFrame,
    regressors: list[str],
    fe_cols: list[str],
    cluster_col: str,
    weight_col: str = "EES",
    outcome: str = "earnings_change",
) -> WLSResult:
    """WLS with fixed effects as explicit dummy columns; TOTAL R^2.

    Dummies are built with ``drop_first=True`` in the order the FE columns are given,
    after an intercept.
    """
    needed = [outcome, weight_col, cluster_col, *regressors, *fe_cols]
    sub = df.dropna(subset=needed).copy()

    parts = [sub[regressors]]
    for col in fe_cols:
        parts.append(
            pd.get_dummies(sub[col], prefix=_fe_prefix(col), drop_first=True, dtype=float)
        )
    X_df = pd.concat(parts, axis=1)
    X_df.insert(0, "const", 1.0)

    y = sub[outcome].to_numpy(dtype=float)
    w = sub[weight_col].to_numpy(dtype=float)
    X = X_df.to_numpy(dtype=float)
    moving_premium = float(np.average(y, weights=w))

    beta, se, n_clusters, rsq = _sandwich(y, X, w, sub[cluster_col].to_numpy())
    idx = X_df.columns
    return WLSResult(
        params=pd.Series(beta, index=idx),
        cluster_bse=pd.Series(se, index=idx),
        cluster_pvalues=pd.Series(_pvalues(beta, se), index=idx),
        nobs=X.shape[0],
        n_clusters=n_clusters,
        rsquared=rsq,
        moving_premium=moving_premium,
        rsquared_is_within=False,
    )


# The old scripts' dummy prefixes, preserved so coefficient indexes match.
_PREFIXES = {
    "year": "yr",
    "dest_sector": "sec",
    "sector": "sec",
    "origin_state": "orig",
    "dest_state": "dest",
    "origin_cbsa": "orig",
    "dest_cbsa": "dest",
}


def _fe_prefix(col: str) -> str:
    return _PREFIXES.get(col, col)


def wls_absorbed(
    df: pd.DataFrame,
    regressors: list[str],
    fe_cols: list[str],
    cluster_col: str | None,
    weight_col: str | None = "EES",
    outcome: str = "earnings_change",
    max_iter: int = 50,
    tol: float | None = 1e-9,
    zero_guard: str = "where",
    require_positive_weight: bool = True,
) -> WLSResult:
    """WLS with fixed effects absorbed by demeaning; TOTAL R^2 (within R^2 also kept).

    ``weight_col=None`` runs the unweighted variant used by warmth_amenity.
    """
    # cluster_col=None gives HC1.
    needed = [outcome, *regressors, *fe_cols] + ([cluster_col] if cluster_col else [])
    if weight_col:
        needed.append(weight_col)
    sub = df.dropna(subset=needed)
    if weight_col and require_positive_weight:
        sub = sub[sub[weight_col] > 0]

    y = sub[outcome].to_numpy(dtype=float)
    X = sub[regressors].to_numpy(dtype=float)
    w = sub[weight_col].to_numpy(dtype=float) if weight_col else None
    moving_premium = float(np.average(y, weights=w)) if w is not None else float(y.mean())

    ids = np.column_stack(
        [pd.factorize(sub[c].astype("string"), sort=True)[0] for c in fe_cols]
    )
    stacked = weighted_demean(
        np.column_stack([y, X]), ids, w,
        max_iter=max_iter, tol=tol, zero_guard=zero_guard,
    )
    y_r, X_r = stacked[:, 0], stacked[:, 1:]

    w_eff = np.ones(len(y_r)) if w is None else w
    beta, se, n_clusters, rsq_within = _sandwich(
        y_r, X_r, w_eff, sub[cluster_col].to_numpy() if cluster_col else None
    )

    # Report a TOTAL R^2, comparable with the dense path. By Frisch-Waugh-Lovell the
    # residuals of the demeaned regression are the full model's residuals, so the residual
    # sum of squares is already right; only the total sum of squares must be taken on the
    # ORIGINAL outcome rather than the demeaned one.
    resid = y_r - X_r @ beta
    ssr = float(np.sum(w_eff * resid**2))
    tss_total = float(np.sum(w_eff * (y - np.average(y, weights=w_eff)) ** 2))
    rsq_total = 1.0 - ssr / tss_total if tss_total > 0 else np.nan

    return WLSResult(
        params=pd.Series(beta, index=regressors),
        cluster_bse=pd.Series(se, index=regressors),
        cluster_pvalues=pd.Series(_pvalues(beta, se), index=regressors),
        nobs=X_r.shape[0],
        n_clusters=n_clusters,
        rsquared=rsq_total,
        moving_premium=moving_premium,
        rsquared_is_within=False,
        rsquared_within_only=rsq_within,
    )
