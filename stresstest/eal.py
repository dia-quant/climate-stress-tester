"""Expected annual loss (EAL) from return-period losses.

Given losses ``L_i`` for events with return periods ``T_i`` (annual exceedance
probability ``p_i = 1 / T_i``), EAL is the area under the loss-exceedance
curve::

    EAL = integral of L(p) dp over p in [0, 1]

We integrate with the trapezoidal rule between the available return periods,
and make two explicit tail assumptions:

* Events rarer than the largest return period cause the same loss as that
  event (a flat tail from p = 0 to 1 / T_max).
* Events more frequent than the smallest return period cause no loss.

An optional flood-protection standard ``protection_rp`` (e.g. a levee designed
for the 100-year flood) removes losses from all events more frequent than that
standard; the curve is interpolated in log(return period) at the cut-off.
"""

from __future__ import annotations

import numpy as np


def expected_annual_loss(
    return_periods: np.ndarray,
    losses: np.ndarray,
    protection_rp: float | None = None,
) -> np.ndarray:
    """Compute EAL along the last axis of ``losses``.

    ``losses`` may have any leading shape; its last axis must line up with
    ``return_periods``. Returns an array of the leading shape.
    """
    rp = np.asarray(return_periods, dtype=float)
    loss = np.asarray(losses, dtype=float)
    if rp.ndim != 1 or loss.shape[-1] != rp.size:
        raise ValueError("losses must have return periods on the last axis")
    if np.any(np.diff(rp) <= 0):
        raise ValueError("return_periods must be strictly increasing")

    if protection_rp is not None and protection_rp > rp[0]:
        if protection_rp >= rp[-1]:
            # Protected against every event on the grid: only the tail remains,
            # starting from the protection standard.
            return loss[..., -1] / protection_rp
        # Insert the protection standard into the grid, then drop more frequent events.
        log_rp = np.log(rp)
        cut = np.log(protection_rp)
        idx = int(np.searchsorted(rp, protection_rp))
        weight = (cut - log_rp[idx - 1]) / (log_rp[idx] - log_rp[idx - 1])
        cut_loss = loss[..., idx - 1] + weight * (loss[..., idx] - loss[..., idx - 1])
        rp = np.concatenate([[protection_rp], rp[idx:]])
        loss = np.concatenate([cut_loss[..., None], loss[..., idx:]], axis=-1)

    p = 1.0 / rp  # decreasing
    body = np.sum(0.5 * (loss[..., 1:] + loss[..., :-1]) * (p[:-1] - p[1:]), axis=-1)
    tail = loss[..., -1] * p[-1]
    return body + tail


def event_loss(
    return_periods: np.ndarray,
    losses: np.ndarray,
    target_rp: float,
    protection_rp: np.ndarray | float | None = None,
) -> np.ndarray:
    """Loss from the event with return period ``target_rp`` (e.g. the 1-in-100 year flood).

    Interpolated linearly in log(return period) along the last axis of
    ``losses``; zero where defences hold against that event
    (``protection_rp >= target_rp``). ``protection_rp`` may be per row.
    """
    rp = np.asarray(return_periods, dtype=float)
    loss = np.asarray(losses, dtype=float)
    if not rp[0] <= target_rp <= rp[-1]:
        raise ValueError(f"target_rp must lie within [{rp[0]}, {rp[-1]}]")
    log_rp = np.log(rp)
    idx = min(int(np.searchsorted(rp, target_rp)), rp.size - 1)
    lo = max(idx - 1, 0)
    if rp[idx] == target_rp:
        value = loss[..., idx]
    else:
        weight = (np.log(target_rp) - log_rp[lo]) / (log_rp[idx] - log_rp[lo])
        value = loss[..., lo] + weight * (loss[..., idx] - loss[..., lo])
    if protection_rp is None:
        return value
    prot = np.broadcast_to(np.asarray(protection_rp, dtype=float), value.shape)
    return np.where(np.nan_to_num(prot, nan=0.0) >= target_rp, 0.0, value)
