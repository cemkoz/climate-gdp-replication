"""Figures 1 and 2 and Extended Data Fig. 1, drawn from the estimates.

Every plotted point comes from the JSON that the scripts in ``analyses/`` save in
``outputs/estimates/``, at full precision. ``assemble()`` below says which analysis feeds
which panel; the drawing code never computes an estimate.

Styling reproduces the published figures exactly: every size, colour, line width, axis
limit and panel position below was read off the vector paths of the manuscript's figures;
the manuscript shrinks the 183 mm figure onto its 6.5 in text block by a factor of
468/518.74 = 0.90222, which the geometry tables undo.

The only hand-entered numbers are the literature benchmarks in Fig. 2a, which come from
other papers and carry their sources inline.

    python exhibits/figures.py

Writes outputs/Fig1, Fig2 and EDFig1 (.pdf and .png), and outputs/figure_data.json, the
plotted values (source data for the figures).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.ticker import FixedLocator, LogLocator, NullFormatter  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config  # noqa: E402
from climatej2j.results import load  # noqa: E402

OUT = config.OUT
DATA = OUT / "figure_data.json"

# ------------------------------------------------------------------------------- style

TEAL = "#1f6f7a"      # states, this paper
ORANGE = "#e08a3c"    # metro areas
RED = "#b5442b"       # literature reference lines / range label
GREY = "#7a7a7a"      # literature estimates
RULE = "#bbbbbb"      # zero lines
SHADE = "#f2e4df"     # "existing range"
LABEL = "#333333"     # state abbreviations
MINUS = "−"

RC = {
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Liberation Sans", "Helvetica", "DejaVu Sans"],
    "font.size": 6.5,
    "axes.labelsize": 7,
    "xtick.labelsize": 6.5,
    "ytick.labelsize": 6.5,
    "legend.fontsize": 6.5,
    "legend.title_fontsize": 6.5,
    "legend.frameon": False,
    "legend.handlelength": 2.2,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.linewidth": 0.6,
    "xtick.major.width": 0.6,
    "ytick.major.width": 0.6,
    "xtick.minor.width": 0.6,
    "pdf.fonttype": 42,
    "savefig.bbox": None,
}

# ---------------------------------------------------------------------------- geometry
#
# Measured from the manuscript PDF, in PDF points: the figure's cropped bounding box, each
# panel's axes frame, and the baseline origin of each panel letter.

SCALE = 0.90222
FIG1 = {"crop": (72.00, 219.55, 540.02, 419.03),
        "axes": [(104.76, 233.51, 293.61, 387.11), (346.49, 233.51, 535.34, 387.11)],
        "letters": [("a", 74.55, 227.37), ("b", 316.27, 227.37)]}
FIG2 = {"crop": (72.00, 206.76, 540.02, 431.82),
        "axes": [(181.98, 233.77, 254.71, 393.56), (329.86, 233.77, 393.09, 393.56),
                 (468.24, 233.77, 528.32, 393.56)],
        "letters": [("a", 74.34, 218.01), ("b", 238.15, 218.01), ("c", 408.97, 218.01)]}


def _canvas(spec):
    plt.rcParams.update(RC)
    x0, y0, x1, y1 = spec["crop"]
    cw, ch = x1 - x0, y1 - y0
    fig = plt.figure(figsize=(cw / SCALE / 72, ch / SCALE / 72))
    axes = [fig.add_axes([(a - x0) / cw, (y1 - d) / ch, (c - a) / cw, (d - b) / ch])
            for a, b, c, d in spec["axes"]]
    for letter, lx, ly in spec["letters"]:
        fig.text((lx - x0) / cw, (y1 - ly) / ch, letter, fontsize=9, fontweight="bold",
                 ha="left", va="baseline")
    return fig, axes


def _save(fig, stem: str) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"{stem}.pdf")
    fig.savefig(OUT / f"{stem}.png", dpi=300)
    plt.close(fig)
    return OUT / f"{stem}.pdf"


def _pct(beta: float, digits: int) -> str:
    return f"{100 * beta:.{digits}f}%".replace("-", MINUS)


# ----------------------------------------------------------------------------- figure 1


def figure1(d: dict) -> Path:
    fig, (ax1, ax2) = _canvas(FIG1)

    # (a) cross-state GDP against temperature, with literature slopes through the mean.
    a = d["fig1a"]
    x = np.array([s["mean_temp"] for s in a["states"]])
    y = np.array([s["ln_gdppc"] for s in a["states"]])
    ax1.scatter(x, y, s=14, color=TEAL, edgecolor="none", zorder=3)
    for s in a["states"]:
        ax1.annotate(s["abbrev"], (s["mean_temp"], s["ln_gdppc"]), xytext=(2.5, 1.5),
                     textcoords="offset points", fontsize=4.8, color=LABEL)
    xs = np.array([4.5, 25.5])
    ax1.plot(xs, a["const"] + a["beta"] * xs, color=TEAL, lw=1.1,
             label=f"OLS fit, {_pct(a['beta'], 1)} per °C")
    for slope, ls, text in ((-0.02, "--", "low"), (-0.20, ":", "high")):
        ax1.plot(xs, a["y_mean"] + slope * (xs - a["x_mean"]), color=RED, lw=0.9, ls=ls,
                 label=f"{_pct(slope, 0)} per °C ({text} end of literature)")
    ax1.set_xlim(4.5, 25.5)
    ax1.set_ylim(10.45, 11.35)
    ax1.xaxis.set_major_locator(FixedLocator(np.arange(5, 25.01, 2.5)))
    ax1.yaxis.set_major_locator(FixedLocator([10.6, 10.8, 11.0, 11.2]))
    ax1.set_xlabel("Mean annual temperature (°C)")
    ax1.set_ylabel("Log real GDP per capita, 2015–2019")
    ax1.legend(loc="lower left")

    # (b) binned scatter of the move premium on the temperature difference.
    b = d["fig1b"]
    bx = np.array([r["x"] for r in b["bins"]])
    by = np.array([r["y"] for r in b["bins"]])
    bn = np.array([r["n"] for r in b["bins"]])
    ax2.axhline(0, color=RULE, lw=0.5, zorder=1)
    ax2.axvline(0, color=RULE, lw=0.5, zorder=1)
    # Marker AREA scales with the square root of the mover count, as in the published
    # figure. At area proportional to movers the tail bins would be invisible (1/7000 of
    # the largest).
    ax2.scatter(bx, by, s=155.6 * np.sqrt(bn / bn.max()), color=TEAL, alpha=0.85,
                edgecolor="none", zorder=3)
    xs = np.array([-25.0, 25.0])
    ax2.plot(xs, b["y_mean"] + b["beta"] * (xs - b["x_mean"]), color=TEAL, lw=1.1,
             label=f"Mover gradient, {_pct(b['beta'], 2)} per °C")
    xs = np.array([-26.0, 26.0])
    ax2.plot(xs, b["y_mean"] - 0.02 * (xs - b["x_mean"]), color=RED, lw=0.9, ls="--",
             label=f"{MINUS}2% per °C (low end of literature)")
    ax2.set_xlim(-26, 26)
    ax2.set_ylim(-0.10, 0.27)
    ax2.xaxis.set_major_locator(FixedLocator([-20, -10, 0, 10, 20]))
    ax2.yaxis.set_major_locator(FixedLocator(np.round(np.arange(-0.10, 0.251, 0.05), 2)))
    ax2.set_xlabel("Destination minus origin temperature (°C)")
    ax2.set_ylabel("Change in log quarterly earnings")
    ax2.legend(loc="upper right")
    return _save(fig, "Fig1")


# ----------------------------------------------------------------------------- figure 2

# Literature benchmarks for Fig. 2a, in % of output per degree C: (label, central, range).
# These are the only plotted numbers not estimated here.
LITERATURE = [
    # Bilal & Kanzig (2026, QJE), Fig. VII: a 1 C local temperature shock lowers GDP
    # by 0.5% on impact and 1% after four years.
    ("Local, transitory shock (B&K, countries)", -1.0, None),
    # Barrage & Nordhaus (2024), DICE-2023: central losses around 2% of GDP per C.
    ("Integrated assessment models", -2.0, None),
    # Reduced-form weather and subnational panels: one to five percent per C
    # (Kalkuhl & Wenz 2020; Waidelich et al. 2024).
    ("Regional weather panels", -3.0, (-5.0, -1.0)),
    # Bilal & Kanzig (2026): "a 2%-3% GDP loss per permanent 1 C increase" in local
    # temperature, their benchmark. The figure plots the upper end.
    ("Local, permanent (B&K, countries)", -3.0, None),
    # Global-temperature identification: twenty to thirty percent per C
    # (Bilal & Kanzig 2026; Neal, Newell & Pitman 2025).
    ("Global temperature (B&K; Neal)", -25.0, (-30.0, -20.0)),
]
EXISTING_RANGE = (2.0, 30.0)   # shaded band, % loss per C

FIG2B_ROWS = [
    ("permanent", "Permanent gradient"),
    ("controls", "+ economic and\ndemographic controls"),
    ("transitory", "Transitory (weather) gradient,\norigin and destination FE"),
    ("net_state", "Net of state income tax"),
    ("net_all", "Net of all income and\npayroll taxes"),
]
BAND_LABELS = {"Exclude 65+ (under 65)": "All under 65"}

# (key, colour, marker, vertical dodge); marker sizes differ by panel, so they are passed in.
SERIES = (("state", TEAL, "o", -0.16), ("metro", ORANGE, "s", +0.16))


def _dodged(ax, rows: list[dict], sizes: tuple[float, float]) -> None:
    """One state and one metro estimate per row, 95% CIs, in percent per C."""
    for i, row in enumerate(rows):
        for key, color, marker, dy in SERIES:
            c = row[key]
            b, lo, hi = 100 * c["beta"], 100 * c["lo"], 100 * c["hi"]
            ax.errorbar(b, i + dy, xerr=[[b - lo], [hi - b]], fmt="none", color=color,
                        ecolor=color, elinewidth=0.8, capsize=1.5, capthick=1.0)
    for i, row in enumerate(rows):
        for (key, color, marker, dy), ms in zip(SERIES, sizes):
            ax.plot(100 * row[key]["beta"], i + dy, marker=marker, ms=ms, color=color,
                    ls="none", zorder=3)
    ax.axvline(0, color=RULE, lw=0.6, zorder=1)
    ax.set_ylim(len(rows) - 0.4, -0.6)
    ax.xaxis.set_major_locator(FixedLocator([-0.5, 0.0]))
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel("Effect on earnings (% per °C)")


def figure2(d: dict) -> Path:
    fig, (axa, axb, axc) = _canvas(FIG2)

    # (a) this paper against the literature, log scale, losses as positive magnitudes.
    ours = d["fig2a_this_paper"]
    rows = [("Movers, metro areas (this paper)", ours["metro"]),
            ("Movers, states (this paper)", ours["state"]),
            ("Cross-state GDP (this paper)", ours["cross_state"])]
    axa.axvspan(*EXISTING_RANGE, color=SHADE, lw=0, zorder=0)
    axa.annotate("existing range", xy=(np.sqrt(np.prod(EXISTING_RANGE)), 1),
                 xycoords=("data", "axes fraction"), xytext=(0, 7.0),
                 textcoords="offset points", ha="center", va="baseline",
                 fontsize=6, color=RED)
    for i, (_, c) in enumerate(rows):
        axa.plot([-100 * c["lo"], -100 * c["hi"]], [i, i], color=TEAL, lw=1.0)
        axa.scatter(-100 * c["beta"], i, s=22, color=TEAL, edgecolor=TEAL,
                    linewidth=0.9, zorder=3)
    for j, (_, central, rng) in enumerate(LITERATURE, start=len(rows)):
        if rng:
            axa.plot([-rng[0], -rng[1]], [j, j], color=GREY, lw=1.0)
        axa.scatter(-central, j, s=22, facecolor="white", edgecolor=GREY,
                    linewidth=0.9, zorder=3)
    labels = [r[0] for r in rows] + [r[0] for r in LITERATURE]
    axa.set_xscale("log")
    axa.set_xlim(60, 0.05)
    axa.xaxis.set_major_locator(FixedLocator([10, 1, 0.1]))
    axa.set_xticklabels([f"{MINUS}10%", f"{MINUS}1%", f"{MINUS}0.1%"])
    axa.xaxis.set_minor_locator(LogLocator(subs=np.arange(2, 10)))
    axa.xaxis.set_minor_formatter(NullFormatter())
    axa.set_yticks(range(len(labels)), labels)
    axa.set_ylim(len(labels) - 0.65, -0.35)
    axa.tick_params(axis="y", length=0)
    axa.set_xlabel("Effect on earnings or output (% per °C, log scale)")

    # (b) the mover regressions.
    b = d["fig2b"]
    _dodged(axb, [b[key] for key, _ in FIG2B_ROWS], sizes=(3.4, 3.0))
    axb.set_yticks(range(len(FIG2B_ROWS)), [label for _, label in FIG2B_ROWS])
    axb.set_xlim(-0.62, 0.22)
    handles = [Line2D([], [], marker=m, ms=ms, color=c, ls="none")
               for (_, c, m, _), ms in zip(SERIES, (3.4, 3.0))]
    axb.legend(handles, ["States", "Metro areas"], title="Mover regressions, this paper",
               loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, handlelength=2.0,
               handletextpad=0.3, columnspacing=1.0, borderaxespad=0.3)

    # (c) by age band.
    c = d["fig2c"]
    _dodged(axc, c, sizes=(3.0, 2.7))
    axc.set_yticks(range(len(c)), [BAND_LABELS.get(r["band"], r["band"]).replace("-", "–")
                                   for r in c])
    axc.axhline(len(c) - 1.5, color=RULE, lw=0.5, ls=":", zorder=1)
    axc.set_xlim(-0.62, 0.45)
    axc.set_ylabel("Age band", labelpad=2.0)
    axc.set_title("By age, this paper", fontsize=6.5, pad=10.0)
    return _save(fig, "Fig2")


# ------------------------------------------------------------------------ ED figure 1


def edfigure1(d: dict) -> Path:
    """Metro binned scatter: a 120 x 78 mm figure with fixed margins and matplotlib's
    default 0.8 pt ticks, as in the manuscript."""
    plt.rcParams.update({**RC, "font.size": 7, "xtick.major.width": 0.8,
                         "ytick.major.width": 0.8})
    fig, ax = plt.subplots(figsize=(120 / 25.4, 78 / 25.4))
    fig.subplots_adjust(left=0.13, right=0.98, bottom=0.16, top=0.95)

    e = d["edfig1"]
    bx = np.array([r["x"] for r in e["bins"]])
    by = np.array([r["y"] for r in e["bins"]])
    bn = np.array([r["n"] for r in e["bins"]])
    ax.axhline(0, color=RULE, lw=0.5)
    ax.axvline(0, color=RULE, lw=0.5)
    # Area ~ sqrt(movers), as in Fig. 1b; the largest bin matches the manuscript's marker.
    ax.scatter(bx, by, s=179.3 * np.sqrt(bn / bn.max()), color=TEAL, alpha=0.85,
               linewidths=0, zorder=3)
    xs = np.array([-28.0, 28.0])
    ax.plot(xs, e["y_mean"] + e["beta"] * (xs - e["x_mean"]), color=TEAL, lw=1.1,
            label=f"Mover gradient, {_pct(e['beta'], 2)} per °C")
    ax.plot(xs, e["y_mean"] - 0.02 * (xs - e["x_mean"]), color=RED, lw=0.9, ls="--",
            label=f"{MINUS}2% per °C (low end of literature)")
    ax.set_xlim(-29, 29)
    ax.set_ylim(-0.1, 0.3)
    ax.set_xlabel("Destination minus origin temperature (°C)")
    ax.set_ylabel("Change in log quarterly earnings")
    ax.legend(loc="upper right")
    return _save(fig, "EDFig1")


# ---------------------------------------------------------------------------- assembly


def assemble() -> dict:
    """The plotted values, gathered from the saved estimates.

      Fig. 1a        cross_section      scatter, fitted line, slope
      Fig. 1b        state_movers       binned scatter + baseline slope
      Fig. 2a        cross_section, state_movers, metro_movers   (baseline slopes)
      Fig. 2b        state_movers, metro_movers   (specifications 1-3)
                     after_tax                    (baseline, net of state / all tax)
      Fig. 2c        age_bands
      ED Fig. 1      metro_movers       binned scatter + baseline slope
    """
    cs, st, me = load("cross_section"), load("state_movers"), load("metro_movers")
    tax, age = load("after_tax"), load("age_bands")

    def pair(state, metro):
        return {"state": state, "metro": metro}

    fig2b = {
        "permanent": pair(st["coefs"][0], me["coefs"][0]),
        "controls": pair(st["coefs"][1], me["coefs"][1]),
        "transitory": pair(st["coefs"][2], me["coefs"][2]),
        # after_tax holds [state baseline, state controls, metro baseline, metro controls]
        "net_state": pair(tax["net_state"]["coefs"][0], tax["net_state"]["coefs"][2]),
        "net_all": pair(tax["net"]["coefs"][0], tax["net"]["coefs"][2]),
    }
    fig1a = {k: cs[k] for k in ("states", "const", "beta", "se", "lo", "hi", "nobs",
                                "x_mean", "y_mean")}
    return {
        "fig1a": fig1a,
        "fig1b": {**st["binned"], **st["coefs"][0]},
        "fig2a_this_paper": {
            "metro": me["coefs"][0], "state": st["coefs"][0],
            "cross_state": {k: cs[k] for k in ("beta", "se", "lo", "hi", "nobs")},
        },
        "fig2b": fig2b,
        "fig2c": age["rows"],
        "edfig1": {**me["binned"], **me["coefs"][0]},
    }


def main() -> None:
    d = assemble()
    OUT.mkdir(parents=True, exist_ok=True)
    DATA.write_text(json.dumps(d, indent=1))
    print(f"wrote {DATA}")
    for path in (figure1(d), figure2(d), edfigure1(d)):
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
