"""Shared core for the paper's analyses.

    climate.py       which temperature series, and the AK/HI fallback
    controls.py      state economic/demographic controls, by year
    panels.py        J2J flow panels and the analysis sample
    estimate.py      WLS, cluster-robust SEs, FE absorption
    crosssection.py  the state cross-section of GDP and temperature
    figures.py       binned means for the binned scatters
    results.py       saving and loading the estimates
    exhibit.py       the SPEC each analysis declares
    io.py            parquet-first loader

Each script under ``analyses/`` is a thin layer over these, so there is one implementation
of the regression to audit.
"""

from . import climate, controls, estimate, io, panels  # noqa: F401

__all__ = ["climate", "controls", "estimate", "io", "panels"]
