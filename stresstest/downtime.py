"""Flood downtime for thermal power plants (business interruption).

Days of disrupted generation as a function of flood depth at the plant, from
the WRI thermal power plant vulnerability factors:

    Luo, T. et al. (2023). Assessing Physical Climate Risks for the European
    Bank for Reconstruction and Development's Power Generation Project
    Investment Portfolio. World Resources Institute working paper,
    doi:10.46830/wriwp.21.00060. (Tidy table via OS-Climate physrisk.)

The published curve is the same for gas and steam (coal, oil, nuclear) units
and for every cooling technology: 1 day at 0.1 m rising to a full year at 1 m.
It applies to any asset with a ``capacity_mw`` value.
"""

from __future__ import annotations

import numpy as np

DEPTH_M = np.array([0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 1.0])
DAYS = np.array([0.0, 1.0, 2.0, 7.0, 14.0, 30.0, 60.0, 180.0, 365.0])
MAX_DAYS = 365.0


def downtime_days(depth_m: np.ndarray | float) -> np.ndarray:
    """Days of disrupted generation for the given flood depth(s) above floor level."""
    depth = np.asarray(depth_m, dtype=float)
    days = np.interp(depth, DEPTH_M, DAYS, right=MAX_DAYS)
    return np.where(depth > 0, days, 0.0)
