"""Extended Data Tables 1-8, filled from the estimates.

``extended_data_template.tex`` (beside this script) is the manuscript's Extended Data file.
This script rewrites only the numeric cells of the table rows it knows, matched by row
label, and leaves every header, label, rule, caption and spacing choice exactly as written,
so the output is the manuscript's file with every number regenerated from the JSON that the
scripts in ``analyses/`` save in ``outputs/estimates/``. ``assemble()`` says which analysis
feeds which table.

Rounding and stars: clustered p-values (*** < .01, ** < .05, * < .10) for the mover tables;
t cut-offs for Extended Data Table 7; and t(46) p-values for Extended Data Table 1, whose
standard errors are HC1. A few numbers inside captions are data too and are filled the same
way (``caption_numbers``); caption wording is left alone.

    python exhibits/extended_data.py [TEMPLATE] [OUT] [-v]

Defaults: exhibits/extended_data_template.tex -> outputs/Extended_Data.tex. The script fails
loudly if a row it expects is missing or has a different number of cells, so a restructured
template cannot be filled silently wrong. -v lists every cell that differs from the
template.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import config  # noqa: E402
from climatej2j.results import load  # noqa: E402

TEMPLATE = HERE / "extended_data_template.tex"
OUT = config.OUT / "Extended_Data.tex"


def assemble() -> dict:
    """The table inputs, gathered from the saved estimates.

      ED Table 1   cross_section                      (three columns)
      ED Table 2   state_movers, metro_movers         (gross rows, controls, fit)
                   after_tax                          (net rows, net-of-all-tax premium)
      ED Table 3   heat_exposure
      ED Table 4   trimming
      ED Table 5   alaska_hawaii
      ED Table 6   clustering
      ED Table 7   warmth_amenity
      ED Table 8   sector_switchers (panel a), short_gaps (panel b)
      ED Fig. 1    metro_movers                       (caption: slope and mean premium)
    """
    st, me, tax = load("state_movers"), load("metro_movers"), load("after_tax")

    def net(values):
        # after_tax holds [state baseline, state controls, metro baseline, metro controls];
        # the table's FE columns (3) and (6) have no net-of-tax estimate.
        return [values[0], values[1], None, values[2], values[3], None]

    return {
        "table1": load("cross_section"),
        "table2": {
            "gross": st["cells"] + me["cells"],
            "net_state": net(tax["net_state"]["cells"]),
            "net_all": net(tax["net"]["cells"]),
            "controls": {v: st["controls"][v] + me["controls"][v] for v in st["controls"]},
            "fit": st["fit"] + me["fit"],
            "premium_net_all": net(tax["net"]["premium"]),
        },
        "table3": load("heat_exposure"),
        "table4": load("trimming")["rows"],
        "table5": load("alaska_hawaii")["rows"],
        "table6": load("clustering"),
        "table7": load("warmth_amenity"),
        "table8": {"panel_a": [r["cells"] for r in load("sector_switchers")["rows"]],
                   "panel_b": load("short_gaps")["rows"]},
        "edfig1": me["coefs"][0],
    }


# ------------------------------------------------------------------------- formatting

def num(x: float, digits: int, star: str = "") -> str:
    s = f"{x:.{digits}f}"
    if s.startswith("-"):
        s = "$-$" + s[1:]
    return s + (f"\\sym{{{star}}}" if star else "")


def stars_p(p: float) -> str:
    return "***" if p < 0.01 else "**" if p < 0.05 else "*" if p < 0.10 else ""


def stars_t(t: float) -> str:
    a = abs(t)
    return "***" if a > 2.576 else "**" if a > 1.96 else "*" if a > 1.645 else ""


def coef(c: dict | None, digits: int = 4, stars=stars_p) -> str:
    return "" if c is None else num(c["b"], digits, stars(c["p"]))


def se(c: dict | None, digits: int = 4) -> str:
    return "" if c is None else f"({c['se']:.{digits}f})"


def coef_t(c: dict | None, digits: int = 4) -> str:
    return "" if c is None else num(c["b"], digits, stars_t(c["b"] / c["se"]))


def count(n: int) -> str:
    return f"{n:,}"


# ------------------------------------------------------------------------ table specs
#
# Each table is an ordered list of (row label as written in the template, cells). A row
# labelled "" is the standard-error line and must immediately follow its coefficient row.

def table1(t: dict) -> list:
    cols = t["columns"]

    def row(label, key, stars=True):
        cells = [c["cells"].get(key) for c in cols]
        fmt = (lambda c: coef(c)) if stars else (lambda c: "" if c is None else num(c["b"], 4))
        return [(label, [fmt(c) for c in cells]), ("", [se(c) for c in cells])]

    return (row("Mean temperature", "mean_temp") + row("ln(Population)", "ln_pop")
            + row("Population density", "pop_density")
            + row("\\% Bachelor's degree", "pct_bachelors")
            + row("\\% Urban population", "pct_urban")
            + row("Working-age share", "working_age_share")
            + row("Constant", "const", stars=False)
            + [("$R^2$", [f"{c['r2']:.3f}" for c in cols]),
               ("$N$", [count(c["nobs"]) for c in cols])])


def table2(t: dict) -> list:
    def block(label, cells):
        return [(label, [coef(c) for c in cells]), ("", [se(c) for c in cells])]

    fit = t["fit"]
    return (block("Temp.\\ difference, gross", t["gross"])
            + block("Temp.\\ difference, net of state tax", t["net_state"])
            + block("Temp.\\ difference, net of all tax", t["net_all"])
            + block("Log population difference", t["controls"]["ln_pop_diff"])
            + block("Population density difference", t["controls"]["pop_density_diff"])
            + block("Bachelor's share difference", t["controls"]["pct_bachelors_diff"])
            + [("Mean premium, gross", [f"{f['premium']:.3f}" for f in fit]),
               ("Mean premium, net of all tax",
                ["" if p is None else f"{p:.3f}" for p in t["premium_net_all"]]),
               ("Observations", [count(f["nobs"]) for f in fit]),
               ("OD pair clusters", [count(f["clusters"]) for f in fit]),
               ("$R^2$", [f"{f['r2']:.3f}" for f in fit])])


ED3_LABELS = ["Mean temperature ($^{\\circ}$C)", "Cooling degree days", "Heating degree days",
              "Hot days ($T_{\\max} > 30\\,^{\\circ}$C)"]


def table3(t: dict) -> list:
    return [(label, [coef(r, 7), se(r, 7), num(r["b"] * r["sd"], 4), count(r["nobs"])])
            for level in ("state", "metro") for label, r in zip(ED3_LABELS, t[level])]


def table4(t: list) -> list:
    labels = ["$|\\Delta T| \\le 5$", "$|\\Delta T| \\le 10$", "$|\\Delta T| \\le 15$",
              "$|\\Delta T| \\le 20$", "No cap"]
    return [(label, [f"{r[g]['kept']:.1f}\\%" if i == 0 else coef(r[g], 6) if i == 1
                     else se(r[g], 6) for g in ("state", "metro") for i in range(3)])
            for label, r in zip(labels, t)]


def table5(t: list) -> list:
    labels = ["Full sample", "Drop AK+HI as destination", "Drop AK+HI as origin",
              "Drop AK+HI on either side"]
    return [(label, [x for g in ("state", "metro")
                     for x in (coef(r[g], 5), se(r[g], 5), count(r[g]["nobs"]))])
            for label, r in zip(labels, t)]


def table6(t: dict) -> list:
    keys = ["beta", "hc1", "od", "origin_year", "dest_year", "origin_geo", "dest_geo",
            "multiway"]
    labels = ["Baseline", "+ econ/demog. controls"]
    return [(label, [num(r[k], 5) for k in keys] + [count(r["nobs"])])
            for level in ("state", "metro") for label, r in zip(labels, t[level])]


def table7(t: dict) -> list:
    cols = t["columns"]

    def block(label, key):
        return [(label, [coef_t(c[key]) for c in cols]), ("", [se(c[key]) for c in cols])]

    return (block("Temperature ($^{\\circ}$C)", "temp")
            + block("Log destination population", "ldpop")
            + block("Log origin population", "lopop")
            + [("Clusters", [count(c["clusters"]) for c in cols]),
               ("Observations", [count(c["nobs"]) for c in cols])])


def table8(t: dict) -> list:
    labels_a = ["Same-sector + sector FE", "All movers, destination-sector FE",
                "All movers, no sector FE"]
    labels_b = ["Same-sector sample, stable jobs only", "All-mover sample, stable jobs only",
                "All-mover sample, adding short-gap moves"]
    rows = []
    for label, cells in zip(labels_a, t["panel_a"]):
        rows += [(label, [coef(c) for c in cells]), ("", [se(c) for c in cells])]
    for label, r in zip(labels_b, t["panel_b"]):
        rows.append((label, [coef(r, 5), se(r, 5),
                             f"\\multicolumn{{2}}{{c}}{{{count(r['nobs'])}}}"]))
    return rows


TABLES = [("table1", table1), ("table2", table2), ("table3", table3), ("table4", table4),
          ("table5", table5), ("table6", table6), ("table7", table7), ("table8", table8)]


def caption_numbers(d: dict) -> list[tuple[str, str]]:
    """(regex, replacement) for the data-derived numbers inside captions. Each pattern
    must match exactly once in the template."""
    nf = d["table7"]["netflow"]
    pct = 100 * (2.718281828459045 ** nf["b0"] - 1)
    s6, m6 = d["table6"]["state"][0], d["table6"]["metro"][0]
    return [
        (r"\(\d[\d,]* state pairs; \d[\d,]* metro pairs\)",
         f"({count(s6['n_od'])} state pairs; {count(m6['n_od'])} metro pairs)"),
        (r"\(\d+ states; \d+ CBSAs\)", f"({s6['n_origin']} states; {m6['n_origin']} CBSAs)"),
        (r"\$e\^\{[\d.]+\}-1 \\approx [\d.]+\$ percent",
         f"$e^{{{nf['b0']:.3f}}}-1 \\approx {pct:.0f}$ percent"),
        (r"\(SE [\d.]+\)", f"(SE {nf['se']:.3f})"),
        (r"\\beta \\approx -?[\d.]+\$", f"\\beta \\approx {d['edfig1']['beta']:.4f}$"),
        (r"roughly \d+ percent average move premium",
         f"roughly {100 * d['edfig1']['premium']:.0f} percent average move premium"),
    ]


# -------------------------------------------------------------------------- template

def _split_row(line: str):
    """'label & a & b \\\\' -> ('label', ['a', 'b']) for a table data row, else None."""
    body = line.rstrip()
    if "&" not in body or not body.endswith("\\\\"):
        return None
    label, *cells = body[:-2].split("&")
    return label, [c.strip() for c in cells]


def _norm(label: str) -> str:
    return " ".join(label.split())


def fill_tabular(lines: list[str], spec: list, name: str, changes: list) -> list[str]:
    out, j, expect_se = [], 0, False
    for line in lines:
        parsed = _split_row(line)
        if parsed is None or j >= len(spec):
            out.append(line)
            continue
        label, cells = parsed
        want_label, new = spec[j]
        if expect_se:
            if _norm(label) != "":
                raise SystemExit(f"{name}: expected the SE row after {spec[j - 1][0]!r}")
        elif _norm(label) != _norm(want_label):
            out.append(line)          # a header or indicator row this script does not own
            continue
        if len(new) != len(cells):
            raise SystemExit(f"{name}: row {want_label!r} has {len(cells)} cells, "
                             f"expected {len(new)}")
        changes += [(name, want_label or f"{spec[j - 1][0]} (SE)", k + 1, old, val)
                    for k, (old, val) in enumerate(zip(cells, new)) if old != val]
        out.append(f"{label.rstrip()} & " + " & ".join(new) + " \\\\")
        j += 1
        expect_se = j < len(spec) and spec[j][0] == ""
    if j != len(spec):
        raise SystemExit(f"{name}: row {spec[j][0]!r} not found in the template")
    return out


def render(template: str, d: dict) -> tuple[str, list]:
    lines = template.split("\n")
    starts = [i for i, l in enumerate(lines) if l.lstrip().startswith("\\begin{tabular}")]
    ends = [i for i, l in enumerate(lines) if l.lstrip().startswith("\\end{tabular}")]
    if len(starts) != len(TABLES) or len(ends) != len(TABLES):
        raise SystemExit(f"template has {len(starts)} tabulars; expected {len(TABLES)}")
    changes: list = []
    for (key, build), a, b in reversed(list(zip(TABLES, starts, ends))):
        lines[a + 1:b] = fill_tabular(lines[a + 1:b], build(d[key]), key, changes)
    text = "\n".join(lines)
    for pattern, repl in caption_numbers(d):
        found = re.findall(pattern, text)
        if len(found) != 1:
            raise SystemExit(f"caption pattern {pattern!r} matched {len(found)} times")
        if found[0] != repl:
            changes.append(("caption", pattern, 0, found[0], repl))
        text = re.sub(pattern, lambda _: repl, text)
    return text, changes


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    template = Path(args[0]) if args else TEMPLATE
    out = Path(args[1]) if len(args) > 1 else OUT
    text, changes = render(template.read_text(encoding="utf-8"), assemble())
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")

    by_table: dict[str, int] = {}
    for c in changes:
        by_table[c[0]] = by_table.get(c[0], 0) + 1
    print(f"wrote {out}\ncells changed relative to the template:")
    for key, _ in TABLES:
        print(f"  {key}: {by_table.get(key, 0)}")
    print(f"  captions: {by_table.get('caption', 0)}")
    if "-v" in sys.argv:
        for c in changes:
            print("   ", c)


if __name__ == "__main__":
    main()
