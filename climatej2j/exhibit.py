"""Machine-readable specification attached to each analysis.

Every module in ``analyses/`` declares a module-level ``SPEC = Spec(...)`` stating what it
estimates: the sample, the outcome, the regressor and its units, the fixed effects, what the
standard errors are clustered on, and what is weighted. ``EXHIBITS.md`` -- the map from each
figure and table in the paper to the code behind it -- is generated from these declarations
rather than written by hand, so it cannot drift from what the code does.

The declaration lives beside the estimation it describes for the same reason: an analysis
whose fixed effects change and whose ``SPEC`` does not is a visible inconsistency in one
file.

Fields are written for an economist reading the paper, not for a programmer reading the
repository: state the estimating equation, the sample, what is being weighted, what the
standard errors are clustered on, and the units of the reported coefficient.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Spec:
    # --- identity -----------------------------------------------------------------
    asset: str                      # estimates file stem, e.g. "state_movers"
    paper: str                      # what it feeds, e.g. "Fig. 2b; Extended Data Table 2"
    title: str                      # what it estimates, in one line
    order: int                      # position in the paper, so docs read in paper order

    # --- econometrics -------------------------------------------------------------
    sample: str                     # the estimation sample in words
    outcome: str                    # dependent variable, with its transformation
    regressor: str                  # regressor of interest, WITH UNITS
    fixed_effects: str
    standard_errors: str
    weights: str
    equation: str = ""              # notation, one line

    # --- provenance ---------------------------------------------------------------
    inputs: tuple[str, ...] = ()    # data/ stems this analysis reads
    controls: str = ""
    notes: str = ""                 # caveats a referee should know

    # --- housekeeping -------------------------------------------------------------
    kind: str = "table"             # "table" | "figure"

    def row(self) -> dict[str, str]:
        return {
            "Paper": self.paper,
            "Asset": self.asset,
            "Sample": self.sample,
            "Outcome": self.outcome,
            "Regressor": self.regressor,
            "Fixed effects": self.fixed_effects,
            "Standard errors": self.standard_errors,
            "Weights": self.weights,
        }


# The specification shared by nearly every J2J analysis. Analyses spread it and override
# only what differs, so a reader can see at a glance what is standard and what is not.
J2J_BASE = dict(
    sample=(
        "LEHD J2JOD End-to-End Stable interstate moves: the worker is employed for the "
        "full quarter at both the origin and destination job. One cell per "
        "(origin, destination, destination NAICS sector, year), 2000-2023."
    ),
    outcome=(
        "Within-worker change in mean quarterly earnings, "
        "log(avg_dest_earn) - log(avg_orig_earn)"
    ),
    regressor=(
        "Destination-minus-origin population-weighted mean annual temperature, "
        "in DEGREES CELSIUS"
    ),
    fixed_effects="Year and destination (common) NAICS sector",
    standard_errors="Cluster-robust on the origin-destination pair",
    weights="EES, the worker-migrant count in the cell",
    equation=(
        "dlog(earn)_{odst} = a + b * dT_{odt} + tau_t + sigma_s + e_{odst}"
    ),
)
