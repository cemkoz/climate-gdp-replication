r"""In-text numbers quoted in the paper's prose.

Not an exhibit -- this produces no table or figure. It regenerates the numbers the paper
states in words, so they can be checked rather than trusted:

  A. The magnitude puzzle. Florida and Wisconsin differ by ~15 degC in population-weighted
     temperature yet have nearly identical GDP per capita.

  B. Metro coverage. The share of the US population living in metropolitan areas, and the
     share of J2J worker-migrant flows that are metro-to-metro.

  C. The gradients quoted in the text, read from the estimates the analyses save in
     outputs/estimates/ (so run this after them; run_all.py does).

    python tools/paper_numbers.py

Writes outputs/paper_numbers.txt.

The gradient assumption in A: the prose applies the literature's low end, 2 percent of
output per degC, and its high end, 20 percent, to the Florida-Wisconsin temperature gap.
The percentages are log points, so the implied shortfall is 1 - exp(-g * gap): "roughly a
quarter, about $15,000" at 2 percent. At 20 percent the implied Florida output is
exp(-0.20 * gap) of Wisconsin's, about one-twentieth.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd

import config
from climatej2j import io
from climatej2j.results import load

YEAR = 2023          # latest year with both BEA real GDP and population-weighted temps
FLORIDA, WISCONSIN = "12", "55"
GRADIENT_PCT_PER_DEGC = 2.0         # the literature's low end, as in the papers' prose
HIGH_GRADIENT_PCT_PER_DEGC = 20.0   # its high end


def f_to_c(f: float) -> float:
    return (f - 32.0) / 1.8


def _round100(x: float) -> str:
    """Nearest hundred."""
    return f"{round(x / 100.0) * 100:,.0f}"


def state_temp_and_pop() -> pd.DataFrame:
    df = io.read_pd("county_panel", usecols=["county", "year", "avgtemp", "population"])
    df["county"] = df["county"].astype(str).str.zfill(5)
    df["state_fips"] = df["county"].str[:2]
    df = df[df["year"] == YEAR].dropna(subset=["avgtemp", "population"])
    df["w"] = df["avgtemp"] * df["population"]
    g = df.groupby("state_fips", as_index=False).agg(
        pop=("population", "sum"), w=("w", "sum")
    )
    g["temp_c"] = f_to_c(g["w"] / g["pop"])
    return g[["state_fips", "pop", "temp_c"]]


def state_gdp() -> pd.DataFrame:
    raw = io.read_pd("state_gdp")
    raw["GeoFIPS"] = raw["GeoFIPS"].astype(str).str.strip().str.strip('"')
    raw["LineCode"] = pd.to_numeric(raw["LineCode"], errors="coerce")
    g = raw[(raw["LineCode"] == 1) & raw["GeoFIPS"].str.match(r"^[0-5]\d000$")].copy()
    g = g[g["GeoFIPS"] != "00000"]
    g["state_fips"] = g["GeoFIPS"].str[:2]
    g["real_gdp"] = pd.to_numeric(g[str(YEAR)], errors="coerce")   # millions
    return g[["state_fips", "real_gdp"]]


def magnitude_puzzle() -> list[str]:
    df = state_temp_and_pop().merge(state_gdp(), on="state_fips")
    df["gdppc"] = df["real_gdp"] * 1e6 / df["pop"]
    row = df.set_index("state_fips")

    fl, wi = row.loc[FLORIDA], row.loc[WISCONSIN]
    gap_c = fl["temp_c"] - wi["temp_c"]
    # Log points: the gradient lowers log output by g per degree.
    penalty_pct = 100.0 * (1.0 - np.exp(-gap_c * GRADIENT_PCT_PER_DEGC / 100.0))
    shortfall = wi["gdppc"] * penalty_pct / 100.0
    share_at_high = 100.0 * np.exp(-gap_c * HIGH_GRADIENT_PCT_PER_DEGC / 100.0)
    income_diff_pct = 100.0 * abs(fl["gdppc"] - wi["gdppc"]) / wi["gdppc"]

    lines = [
        "A. MAGNITUDE PUZZLE (Florida vs. Wisconsin)",
        f"  Source: county_panel (pop-weighted avg temp, degF -> degC),",
        f"          state_gdp real GDP (LineCode 1, millions chained 2017 $), {YEAR}.",
        f"  Florida   (FIPS {FLORIDA}): temp = {fl['temp_c']:.2f} degC, "
        f"pop = {int(fl['pop']):,}, GDP per capita = ${fl['gdppc']:,.0f}",
        f"  Wisconsin (FIPS {WISCONSIN}): temp = {wi['temp_c']:.2f} degC, "
        f"pop = {int(wi['pop']):,}, GDP per capita = ${wi['gdppc']:,.0f}",
        f"  Temperature gap (FL - WI) = {gap_c:.2f} degC",
        f"  Implied shortfall at {GRADIENT_PCT_PER_DEGC:g}%/degC = 1 - exp(-{GRADIENT_PCT_PER_DEGC / 100:g} "
        f"x gap) = {penalty_pct:.2f}% (~${shortfall:,.0f} per person, vs. Wisconsin)",
        f"  Implied FL output at {HIGH_GRADIENT_PCT_PER_DEGC:g}%/degC = exp(-{HIGH_GRADIENT_PCT_PER_DEGC / 100:g} "
        f"x gap) = {share_at_high:.1f}% of Wisconsin's",
        f"  Actual GDP-per-capita gap (FL vs WI) = {income_diff_pct:.2f}%",
    ]
    # Dollar figures are quoted to the nearest hundred.
    lines.append(f"  As quoted (nearest $100): Florida ${_round100(fl['gdppc'])}, Wisconsin "
                 f"${_round100(wi['gdppc'])}, shortfall at "
                 f"{GRADIENT_PCT_PER_DEGC:g}%/degC ${_round100(shortfall)}")
    return lines


def metro_coverage() -> list[str]:
    cw = io.read_pd("cbsa_county_crosswalk",
                    usecols=["cbsa_code", "cbsa_type", "county_fips"],
                    dtype={"county_fips": str})
    metro_counties = set(
        cw[cw["cbsa_type"] == "metro"]["county_fips"].astype(str).str.zfill(5)
    )

    pop = io.read_pd("county_panel", usecols=["county", "year", "population"])
    pop["county"] = pop["county"].astype(str).str.zfill(5)
    pop = pop[(pop["year"] == YEAR)].dropna(subset=["population"])
    metro_pop = pop[pop["county"].isin(metro_counties)]["population"].sum()
    total_pop = pop["population"].sum()
    pop_share = 100.0 * metro_pop / total_pop

    fl = io.read_pd("j2j_metro_flows_annual",
                    usecols=["origin_cbsa", "dest_cbsa", "EES"],
                    dtype={"origin_cbsa": str, "dest_cbsa": str})
    for c in ("origin_cbsa", "dest_cbsa"):
        fl[c] = fl[c].astype(str).str.zfill(5)
    # LEHD codes a nonmetropolitan balance-of-state area as a CBSA ending in 999.
    is_metro = ~fl["origin_cbsa"].str.endswith("999") & ~fl["dest_cbsa"].str.endswith("999")
    flow_share = 100.0 * fl.loc[is_metro, "EES"].sum() / fl["EES"].sum()

    lines = [
        "",
        "B. METRO COVERAGE",
        f"  Population share (metropolitan statistical areas), {YEAR}:",
        f"    metro pop = {int(metro_pop):,} / total = {int(total_pop):,} "
        f"= {pop_share:.1f}%  ({len(metro_counties):,} metro counties)",
        "  Worker-migrant-flow share (metro-to-metro), pooled over all years:",
        f"    metro EES = {fl.loc[is_metro, 'EES'].sum():,.0f} / "
        f"total = {fl['EES'].sum():,.0f} = {flow_share:.1f}%",
    ]
    return lines


def _pct(b: float, digits: int = 2) -> str:
    return f"{100 * b:+.{digits}f}%"


def gradients() -> list[str]:
    st, me = load("state_movers"), load("metro_movers")
    age, sec, gap = load("age_bands"), load("sector_switchers"), load("short_gaps")
    lines = ["", "C. GRADIENTS QUOTED IN THE TEXT (percent per degC; full precision in brackets)"]

    def line(label, c):
        lines.append(f"  {label:58s} {_pct(c['beta'])}  [{c['beta']:+.6f}, SE {c['se']:.6f}]")

    for i, spec in enumerate(("baseline", "+ controls", "+ origin & destination FE")):
        line(f"State movers, {spec}", st["coefs"][i])
        line(f"Metro movers, {spec}", me["coefs"][i])
    fs, fm = st["coefs"][0], me["coefs"][0]
    lines.append(f"  State baseline sample: {fs['nobs']:,} cells, {fs['clusters']:,} "
                 f"state-pair clusters")
    lines.append(f"  Metro baseline sample: {fm['nobs']:,} cells, {fm['clusters']:,} "
                 f"metro-pair clusters")

    rows = {r["band"]: r for r in age["rows"]}
    line("Age 65+, state", rows["65+"]["state"])
    line("Age 65+, metro", rows["65+"]["metro"])
    line("Under 65, state", rows["Exclude 65+ (under 65)"]["state"])
    line("Under 65, metro", rows["Exclude 65+ (under 65)"]["metro"])

    # Extended Data Table 8: the gradient across the broadened samples.
    for label, cols in (("uncontrolled", (0,)), ("with and without controls", (0, 1))):
        state = [r["cells"][k]["b"] for r in sec["rows"] for k in cols] + \
                [r["b"] for r in gap["rows"]]
        metro = [r["cells"][2 + k]["b"] for r in sec["rows"] for k in cols]
        lines.append(f"  ED Table 8 range, {label}: state {_pct(max(state))} to "
                     f"{_pct(min(state))}; metro {_pct(max(metro))} to {_pct(min(metro))}")
    return lines


def main() -> int:
    config.ensure_dirs()
    l1 = magnitude_puzzle()
    l2 = metro_coverage()
    l3 = gradients()

    report = ["Paper in-text numbers (tools/paper_numbers.py)", "=" * 60,
              f"Reference year for A and B: {YEAR}", ""] + l1 + l2 + l3
    txt = config.OUT / "paper_numbers.txt"
    txt.write_text("\n".join(report) + "\n", encoding="utf-8")
    print("\n".join(report))
    print(f"\nwrote {txt}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
