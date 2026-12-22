"""Build data/ from the authors' full data tree.

This is the slimming step, and it is shipped as documentation rather than as something a
replicator runs: it needs the ~175 GB of source data, which is not part of the package.
Read it to see exactly which files and columns were dropped on the way to the 493 MB in
``data/``, and why each cut cannot change a result. DATA.md summarises the same thing in
prose.

    python stage0_raw/build_inputs.py [--repo-data PATH] [--force]

What it cuts, and why:

  * ``data/final/data.csv`` 37 MB x 32 cols -> ``county_panel.parquet`` ~1 MB x 4 cols.
    Only county, year, avgtemp and population are ever read, always through an explicit
    usecols whitelist. The other 28 columns are the IRS migration block, BEA income, and
    derived climate/population columns nothing consumes.
  * ``maxtemp`` / ``mintemp`` / ``precipitation`` (100 MB) dropped. They entered only
    through an inner join in assemble_panel.py; all four nClimDiv files have identical
    (county, year) keys, so the join was a no-op.
  * Both quarterly flow panels (2.1 GB) dropped -- no exhibit of the paper reads them.
  * ``j2j_metro_flows_age_samesector`` 0.7 GB -> the usable-row slice for the metro age
    bands of Fig. 2c (the same-sector age panel).
  * ``j2j_metro_flows_corridor_totals`` -- LEHD all-industry corridor totals, for the
    warmth-as-amenity analysis (Extended Data Table 7).
  * ``EE`` and ``n_quarters`` pruned from the flow panels; no exhibit reads them.
  * Nothing derived from IPUMS microdata is built except the two bachelor's-share tables
    (``state_education``, ``state_education_annual``), which are state-level aggregates.

Nothing here is destructive: the source data tree is only ever read.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

import polars as pl

CODE_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REPO_DATA = CODE_ROOT.parents[1] / "data"
OUT = CODE_ROOT / "data"

# Columns no exhibit reads. EES is the weight; EE is the unrestricted flow count
# and n_quarters a construction diagnostic.
FLOW_DROP = ["EE", "n_quarters"]

# (source rel path under data/, output stem, columns to drop)
FLOW_PANELS = [
    ("intermediate/j2j_state_flows_annual", "j2j_state_flows_annual", FLOW_DROP),
    ("intermediate/j2j_state_flows_samesector", "j2j_state_flows_samesector", FLOW_DROP),
    ("intermediate/j2j_state_flows_annual_allstable", "j2j_state_flows_annual_allstable", FLOW_DROP),
    ("intermediate/j2j_metro_flows_annual", "j2j_metro_flows_annual", FLOW_DROP),
    ("intermediate/j2j_metro_flows_samesector", "j2j_metro_flows_samesector", FLOW_DROP),
    # LEHD all-industry corridor totals (year, origin, dest, EES, n_quarters): the flow
    # variable of the warmth-as-amenity analysis.
    ("intermediate/j2j_metro_flows_corridor_totals", "j2j_metro_flows_corridor_totals", ["n_quarters"]),
    # State age-margin panel, for the state age bands of Fig. 2c. Built from the LEHD
    # sa_f_gs_n variant (sex by age, no sector detail).
    ("intermediate/j2j_state_flows_annual_byage", "j2j_state_flows_annual_byage", []),
]

# Small lookups and derived panels, copied wholesale.
SMALL = [
    ("intermediate/state_avgtemp", "state_avgtemp"),
    ("intermediate/metro_avgtemp", "metro_avgtemp"),
    ("intermediate/state_climate_daily", "state_climate_daily"),
    ("intermediate/metro_climate_daily", "metro_climate_daily"),
    ("intermediate/cbsa_county_crosswalk", "cbsa_county_crosswalk"),
    ("intermediate/state_area", "state_area"),
    # ACS 2015-2019 bachelor's share (25+), for the cross-section (Fig. 1a, Extended Data
    # Table 1); aggregated from the IPUMS microdata by pums_state_education.py.
    ("intermediate/state_education", "state_education"),
    # The same share by YEAR, 2000-2024, for the mover controls; from
    # pums_state_education_annual.py (2000: the census 1% sample).
    ("intermediate/state_education_annual", "state_education_annual"),
    ("intermediate/state_urbanization", "state_urbanization"),
    ("intermediate/state_working_age", "state_working_age"),
    # No other IPUMS-derived file is built: IPUMS terms allow publishing only the subset a
    # publication needs.
    ("final/SAGDP1__ALL_AREAS_1997_2024", "state_gdp"),
]

COUNTY_PANEL_COLS = ["county", "year", "avgtemp", "population"]


def _src(repo_data: Path, rel: str) -> Path:
    base = repo_data / rel
    for suffix in (".parquet", ".csv"):
        cand = base.with_suffix(suffix)
        if cand.exists():
            return cand
    raise SystemExit(f"missing source: {base}.csv/.parquet")


def _read(path: Path, columns=None) -> pl.DataFrame:
    if path.suffix == ".parquet":
        return pl.read_parquet(path, columns=columns)
    return pl.read_csv(path, columns=columns, infer_schema_length=10000)


def _write(df: pl.DataFrame, stem: str) -> tuple[int, int]:
    dst = OUT / f"{stem}.parquet"
    dst.parent.mkdir(parents=True, exist_ok=True)
    df.write_parquet(dst, compression="zstd")
    return len(df), dst.stat().st_size


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build_county_panel(repo_data: Path) -> None:
    """37 MB x 32 columns -> ~1 MB x 4. See module docstring."""
    src = _src(repo_data, "final/data")
    df = _read(src, columns=COUNTY_PANEL_COLS)
    n, size = _write(df, "county_panel")
    print(f"  county_panel            {n:>10,} rows  {size/1e6:>7.1f} MB  (from {src.stat().st_size/1e6:.0f} MB x 32 cols)")


def build_metro_age_cells(repo_data: Path) -> None:
    """Prune the metro SAME-SECTOR age panel to the cells the age bands of Fig. 2c need.

    Despite the function name, NO aggregation happens. The age analysis estimates the
    baseline specification separately within each LEHD age band, so the regression's
    cells ARE the panel rows -- there is nothing to collapse without changing the
    estimate. The reduction is therefore column pruning plus dropping rows that cannot
    enter any regression (zero or missing weight, missing earnings).

    Because only unusable rows are dropped, the coefficients are unchanged by construction.
    That is an argument, not a test -- there is no automated check against the full panel,
    and adding one would require shipping the 1.3 GB original.
    """
    src = _src(repo_data, "intermediate/j2j_metro_flows_age_samesector")
    keep = [
        "year", "origin_cbsa", "dest_cbsa", "sector", "agegrp",
        "EES", "avg_orig_earn", "avg_dest_earn",
    ]
    lf = pl.scan_parquet(src) if src.suffix == ".parquet" else pl.scan_csv(src, infer_schema_length=10000)
    df = (
        lf.select(keep)
        .filter(
            pl.col("EES").is_not_null()
            & (pl.col("EES") > 0)
            & pl.col("avg_orig_earn").is_not_null()
            & pl.col("avg_dest_earn").is_not_null()
        )
        .collect()
    )
    n, size = _write(df, "j2j_metro_flows_age_samesector")
    dst = OUT / "j2j_metro_flows_age_samesector.parquet"
    (OUT / "j2j_metro_flows_age_samesector.sha256").write_text(
        _sha256(dst) + "\n", encoding="utf-8"
    )
    print(f"  metro_age_cells         {n:>10,} rows  {size/1e6:>7.1f} MB  (from {src.stat().st_size/1e6:.0f} MB)")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo-data", type=Path, default=DEFAULT_REPO_DATA)
    ap.add_argument("--force", action="store_true", help="rebuild files that already exist")
    args = ap.parse_args()

    if not args.repo_data.is_dir():
        raise SystemExit(f"--repo-data not found: {args.repo_data}")

    OUT.mkdir(parents=True, exist_ok=True)
    print(f"source: {args.repo_data}")
    print(f"target: {OUT}\n")

    def done(stem: str) -> bool:
        return (OUT / f"{stem}.parquet").exists() and not args.force

    print("flow panels (column-pruned):")
    for rel, stem, drop in FLOW_PANELS:
        if done(stem):
            print(f"  {stem:<38s} exists, skipped")
            continue
        try:
            src = _src(args.repo_data, rel)
        except SystemExit as exc:
            print(f"  {stem:<38s} MISSING ({exc})")
            continue
        df = _read(src)
        dropped = [c for c in drop if c in df.columns]
        df = df.drop(dropped)
        n, size = _write(df, stem)
        print(f"  {stem:<38s} {n:>10,} rows  {size/1e6:>7.1f} MB  "
              f"(from {src.stat().st_size/1e6:>7.1f} MB, dropped {dropped})")

    print("\nderived panels:")
    if not done("county_panel"):
        build_county_panel(args.repo_data)
    else:
        print("  county_panel                           exists, skipped")
    if not done("j2j_metro_flows_age_samesector"):
        build_metro_age_cells(args.repo_data)
    else:
        print("  j2j_metro_flows_age_samesector         exists, skipped")

    print("\nlookups:")
    for rel, stem in SMALL:
        if done(stem):
            print(f"  {stem:<38s} exists, skipped")
            continue
        try:
            src = _src(args.repo_data, rel)
        except SystemExit as exc:
            print(f"  {stem:<38s} MISSING ({exc})")
            continue
        n, size = _write(_read(src), stem)
        print(f"  {stem:<38s} {n:>10,} rows  {size/1e6:>7.2f} MB")

    total = sum(f.stat().st_size for f in OUT.glob("*.parquet"))
    print(f"\ntotal: {total/1e6:.0f} MB across {len(list(OUT.glob('*.parquet')))} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
