"""Parquet-first data loader.

Resolves every read against the package's ``data/`` directory.

``rel`` is a data-root-relative path WITHOUT extension, e.g. ``"j2j_state_flows_annual"``.
Parquet is preferred; a CSV of the same stem is the fallback, so a partially converted
data directory still works.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import polars as pl

from config import DATA


def resolve(rel: str) -> Path:
    base = DATA / rel
    parquet = base.with_suffix(".parquet")
    if parquet.exists():
        return parquet
    return base.with_suffix(".csv")


def exists(rel: str) -> bool:
    return resolve(rel).exists()


def _require(rel: str) -> Path:
    path = resolve(rel)
    if not path.exists():
        raise SystemExit(
            f"missing input: {rel}\n"
            f"  looked for {path}\n"
            f"  build it with:  python stage0_raw/build_inputs.py"
        )
    return path


def read_pd(rel: str, usecols=None, dtype=None, **kwargs) -> pd.DataFrame:
    """pandas read of ``rel``. ``dtype`` is re-applied after a parquet read so the
    parquet path behaves exactly like the CSV path (e.g. forcing a FIPS column to str
    before the caller zero-pads it)."""
    path = _require(rel)
    if path.suffix == ".parquet":
        df = pd.read_parquet(path, columns=list(usecols) if usecols else None)
        if dtype:
            for col, typ in dtype.items():
                if col in df.columns:
                    df[col] = df[col].astype(typ)
        return df
    return pd.read_csv(path, usecols=usecols, dtype=dtype, **kwargs)


def read_pl(rel: str, columns=None, schema_overrides=None, **kwargs) -> pl.DataFrame:
    path = _require(rel)
    if path.suffix == ".parquet":
        df = pl.read_parquet(path, columns=list(columns) if columns else None)
        if schema_overrides:
            df = df.with_columns(
                [pl.col(c).cast(t) for c, t in schema_overrides.items() if c in df.columns]
            )
        return df
    return pl.read_csv(
        path, columns=columns, schema_overrides=schema_overrides, **kwargs
    )
