"""Paths and the paper's fixed choices.

Everything the analysis reads lives under ``data/``, so the directory can be zipped and run
on its own. Everything it writes goes to ``outputs/``: the estimates as JSON in
``outputs/estimates/``, then the paper's figures and Extended Data file beside them.
"""

from __future__ import annotations

from pathlib import Path

CODE_ROOT = Path(__file__).resolve().parent
DATA = CODE_ROOT / "data"
OUT = CODE_ROOT / "outputs"
OUT_ESTIMATES = OUT / "estimates"

# ---------------------------------------------------------------- analysis window
#
# The estimation window, applied explicitly by ``climatej2j.panels`` and by the two loaders
# outside it (the age bands and the migration flows), so that extending a climate series can
# never silently widen a sample. County temperatures end in 2023; the J2J flows run to 2024.
YEAR_MIN, YEAR_MAX = 2000, 2023


def in_window(years):
    """Boolean mask for a year Series/array."""
    return (years >= YEAR_MIN) & (years <= YEAR_MAX)


# ---------------------------------------------------------------- climate series
#
# Temperatures are NOAA nClimDiv monthly county data, population-weighted to states and
# CBSAs. The heat-exposure analysis (Extended Data Table 3) needs daily data -- degree days
# and hot-day counts -- and reads NOAA nClimGrid-Daily instead, by passing its source
# explicitly; nothing else does.
CLIMATE_SOURCE = "nclimdiv"


def climate_source() -> str:
    return CLIMATE_SOURCE


def ensure_dirs() -> None:
    OUT_ESTIMATES.mkdir(parents=True, exist_ok=True)
