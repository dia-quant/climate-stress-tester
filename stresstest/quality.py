"""Data-quality checks and plain-English explanations for review flags.

``check_matrix`` turns everything the engine knows about result quality into a
small grid: one row per asset, one column per check, each cell a status
(``critical`` / ``warning`` / ``info`` / ``ok``) plus a short label. The
dashboard draws it as a heat map so problem assets stand out at a glance.

``explain`` writes a short paragraph on why an asset's flood result looks the
way it does, from the same depth and defence numbers the engine used.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .engine import NODATA_THRESHOLD, REVIEW_CHRONIC_DAYS, REVIEW_EAL_PCT, TOTAL, StressTestResult
from .hazards.flood import COASTAL, RETURN_PERIODS, RIVERINE
from .hazards.wind import WIND, v_half_for
from .screening import LEVELS

SEVERITY = {"critical": 3, "warning": 2, "info": 1, "ok": 0}
CHECKS = {
    "loss": (
        "Loss Level",
        "Highest expected annual loss in any scenario, as % of value. Above "
        f"{REVIEW_EAL_PCT:g}% a year is flagged: a standing asset rarely loses that much every year.",
    ),
    "chronic": (
        "Chronic Flooding",
        "Water above floor level in today's 1-in-2 year flood with no defence: "
        "the point may be in a river channel, or the site floods most years.",
    ),
    "spread": (
        "Model Agreement",
        "Spread of climate models around the central estimate (worst scenario, "
        "last horizon). Wide means the models disagree about this location.",
    ),
    "coverage": (
        "Flood Data",
        "Whether the flood maps have data at this point. Shoreline sites often fall on a water cell: they are "
        "read at the nearest land cell within about 5 km (Snapped), or treated as dry if there is none.",
    ),
    "defences": (
        "Defence Data",
        "Where the flood defence standard comes from: the portfolio (site data), the FLOPROS default, or none.",
    ),
    "wildfire": (
        "Wildfire",
        "Screening level, 2050 under SSP5-8.5 (annual wildfire probability). Not in loss figures.",
    ),
    "hail": (
        "Hail",
        "Screening level, 2050 under SSP5-8.5 (days a year with hail of 5 cm or more). Not in loss figures.",
    ),
    "downtime": (
        "Plant Downtime",
        "Heat and drought downtime for power plants, worst scenario, days a year. Above 30 is flagged: the "
        "drought index is unreliable in very dry regions.",
    ),
}
SCREENING_CHECKS = ("wildfire", "hail")
HAZARD_WORDS = {RIVERINE: "river flooding", COASTAL: "coastal flooding"}


def _worst_horizon(result: StressTestResult) -> tuple[str, str]:
    future = result.totals[result.totals["scenario"] != "baseline"]
    scenario = "ssp585" if "ssp585" in set(future["scenario"]) else future["scenario"].iloc[0]
    horizon = max(future[future["scenario"] == scenario]["horizon"])
    return scenario, horizon


def check_matrix(result: StressTestResult) -> pd.DataFrame:
    """One row per asset; for each check a ``<check>_status`` and ``<check>_label`` column.

    Also ``severity`` (highest status, as a number) and ``issues`` (count of
    critical and warning cells), for sorting.
    """
    pf = result.portfolio.set_index("asset_id")
    a = result.assets[(result.assets["hazard"] == TOTAL) & (result.assets["metric"] == "eal")]
    worst_pct = a.groupby("asset_id")["central_pct"].max()
    scenario, horizon = _worst_horizon(result)
    last = a[(a["scenario"] == scenario) & (a["horizon"] == horizon)].set_index("asset_id")

    chronic = set(result.review.loc[result.review["reason"].str.startswith("chronic"), "asset_id"])
    rp = list(RETURN_PERIODS)
    d = result.depths
    nodata = d[d[rp].isna().all(axis=1) | (d[rp] < NODATA_THRESHOLD).any(axis=1)]
    gaps = nodata.groupby("asset_id")["hazard"].apply(set)
    snaps = result.snapped if result.snapped is not None else pd.DataFrame(columns=["asset_id", "km"])
    snapped_km = snaps.groupby("asset_id")["km"].max().to_dict()
    prot = result.protection.groupby("asset_id")["protection_source"].agg(lambda s: set(s))
    prot_rp = result.protection.groupby("asset_id")["protection_rp"].min()

    rows = []
    for asset_id in pf.index:
        row = {"asset_id": asset_id, "name": pf.at[asset_id, "name"]}
        pct = float(worst_pct.get(asset_id, 0.0))
        if pct >= 2 * REVIEW_EAL_PCT:
            row["loss_status"] = "critical"
        elif pct > REVIEW_EAL_PCT:
            row["loss_status"] = "warning"
        elif pct > 0:
            row["loss_status"] = "info"
        else:
            row["loss_status"] = "ok"
        row["loss_label"] = f"{pct:.1f}%" if pct > 0 else "None"

        row["chronic_status"] = "critical" if asset_id in chronic else "ok"
        row["chronic_label"] = "Yes" if asset_id in chronic else "No"

        if asset_id in last.index and last.at[asset_id, "central_pct"] >= 0.5:
            lo, mid, hi = (last.at[asset_id, c] for c in ("low_pct", "central_pct", "high_pct"))
            ratio = (hi - lo) / mid if mid else 0
            row["spread_status"] = "warning" if ratio > 2 else "ok"
            row["spread_label"] = f"{lo:.1f}–{hi:.1f}%"
        else:
            row["spread_status"], row["spread_label"] = "ok", "n/a"

        missing = gaps.get(asset_id, set())
        if missing:
            row["coverage_status"] = "warning"
            row["coverage_label"] = (
                "No Data"
                if len(missing) > 1
                else {RIVERINE: "No River Data", COASTAL: "No Coastal Data"}[missing.pop()]
            )
        elif asset_id in snapped_km:
            row["coverage_status"] = "info"
            row["coverage_label"] = f"Snapped {snapped_km[asset_id]:.1f} km"
        else:
            row["coverage_status"], row["coverage_label"] = "ok", "Complete"

        sources = prot.get(asset_id, {"none"})
        if "portfolio" in sources:
            row["defences_status"], row["defences_label"] = "ok", "Site Data"
        elif sources == {"none"}:
            row["defences_status"], row["defences_label"] = "warning", "None Assumed"
        else:
            standard = prot_rp.get(asset_id, np.nan)
            row["defences_status"] = "info"
            row["defences_label"] = f"Default 1-in-{standard:,.0f}" if not np.isnan(standard) else "Default"
        rows.append(row)

    chronic_worst = (
        result.chronic.groupby(["asset_id", "scenario", "horizon"])["central"].sum().groupby("asset_id").max()
        if result.chronic is not None and not result.chronic.empty
        else pd.Series(dtype=float)
    )
    for row in rows:
        days = chronic_worst.get(row["asset_id"])
        if days is None or np.isnan(days):
            row["downtime_status"], row["downtime_label"] = "ok", "n/a"
        else:
            row["downtime_status"] = "warning" if days > REVIEW_CHRONIC_DAYS else ("info" if days >= 1 else "ok")
            row["downtime_label"] = f"{days:.1f} d/yr"

    scr = (
        result.screening[result.screening["period"] == "2050"].set_index(["asset_id", "screen"])
        if result.screening is not None and not result.screening.empty
        else None
    )
    for row in rows:
        for key in ("wildfire", "hail"):
            if scr is None or (row["asset_id"], key) not in scr.index:
                row[f"{key}_status"], row[f"{key}_label"] = "ok", "n/a"
                continue
            lv = int(scr.at[(row["asset_id"], key), "level"])
            row[f"{key}_status"] = "warning" if lv >= 4 else ("info" if lv >= 2 else "ok")
            row[f"{key}_label"] = LEVELS[lv]

    m = pd.DataFrame(rows)
    # Screening levels are context, not result-quality problems: they don't count as issues.
    statuses = m[[f"{c}_status" for c in CHECKS if c not in SCREENING_CHECKS]]
    m["severity"] = statuses.apply(lambda r: max(SEVERITY[s] for s in r), axis=1)
    m["issues"] = statuses.isin(["critical", "warning"]).sum(axis=1)
    m["worst_pct"] = m["asset_id"].map(worst_pct).fillna(0.0)
    return m.sort_values(["severity", "issues", "worst_pct"], ascending=False).reset_index(drop=True)


def _depth_at(curve: np.ndarray, rp: float) -> float:
    return float(np.interp(np.log(rp), np.log(RETURN_PERIODS), np.clip(curve, 0, None)))


def _explain_wind(
    result: StressTestResult, asset_id: str, scenario: str, horizon: str, today: float, future: float
) -> dict:
    pf = result.portfolio.set_index("asset_id").loc[asset_id]
    w = result.assets[(result.assets["asset_id"] == asset_id) & (result.assets["hazard"] == WIND)]
    r100 = w[(w["metric"] == "loss_rp100") & (w["scenario"] == scenario) & (w["horizon"] == horizon)]
    pct100 = float(r100["central_pct"].iloc[0]) if len(r100) else 0.0
    _, basin = v_half_for(pf.get("country"))
    basin_text = "the global calibration" if basin == "global" else f"the {basin} basin calibration"
    points = [
        f"Loss is driven by tropical cyclone wind: {today:.1f}% of value a year today, {future:.1f}% in this "
        "scenario (all hazards).",
        f"A 1-in-100 year storm would damage about {pct100:.0f}% of the asset's value in this scenario.",
        f"Damage follows {basin_text} of Eberenz et al. (2021), fitted to aggregate economic losses (mostly "
        "housing), so it likely overstates damage to an engineered plant.",
        "There is no defence or design-wind-speed adjustment: the plant's actual wind rating is not used.",
    ]
    if horizon == "2080":
        points.append("Cyclone projections run to 2050; 2080 is held at the 2050 level.")
    return {
        "headline": "Tropical cyclone wind drives this result.",
        "points": points,
        "actions": [
            "Confirm the plant's design wind speed and structural standard.",
            "Check property insurance cover for windstorm (insured_share).",
        ],
    }


def explain(result: StressTestResult, asset_id: str, scenario: str, horizon: str) -> dict:
    """Plain-English reasons behind an asset's flood or wind result.

    Returns ``headline`` (one sentence), ``points`` (short bullet strings) and
    ``actions`` (what data would firm the number up).
    """
    pf = result.portfolio.set_index("asset_id").loc[asset_id]
    a = result.assets[(result.assets["asset_id"] == asset_id) & (result.assets["metric"] == "eal")]
    sel = a[(a["scenario"] == scenario) & (a["horizon"] == horizon) & (a["hazard"] != TOTAL)]
    if sel.empty or sel["central"].sum() <= 0:
        return {
            "headline": "No flood or wind loss is expected here in this scenario.",
            "points": [],
            "actions": [],
        }
    hazard = sel.sort_values("central", ascending=False)["hazard"].iloc[0]
    today = a[(a["scenario"] == "baseline") & (a["hazard"] == TOTAL)]["central_pct"].iloc[0]
    future = a[(a["scenario"] == scenario) & (a["horizon"] == horizon) & (a["hazard"] == TOTAL)]["central_pct"].iloc[0]
    if hazard == WIND:
        return _explain_wind(result, asset_id, scenario, horizon, today, future)

    d = result.depths[(result.depths["asset_id"] == asset_id) & (result.depths["hazard"] == hazard)]
    rp = list(RETURN_PERIODS)
    base = d[d["scenario"] == "baseline"]
    fut = d[(d["scenario"] == scenario) & (d["horizon"] == horizon)]
    base_curve = base[rp].to_numpy(dtype=float)[0] if len(base) else np.zeros(len(rp))
    fut_curve = np.median(fut[rp].to_numpy(dtype=float), axis=0) if len(fut) else base_curve
    prot = result.protection.set_index(["asset_id", "hazard"])
    design = float(prot.at[(asset_id, hazard), "protection_rp"])
    source = prot.at[(asset_id, hazard), "protection_source"]

    points = [
        f"Loss is driven by {HAZARD_WORDS[hazard]}: {today:.1f}% of value a year today, "
        f"{future:.1f}% in this scenario.",
        f"A 1-in-100 year flood reaches {_depth_at(base_curve, 100):.1f} m today and "
        f"{_depth_at(fut_curve, 100):.1f} m in this scenario (model median).",
    ]
    if not np.isnan(design) and len(fut):
        eff = fut["protection_rp"].to_numpy(dtype=float)
        lo, hi = np.nanmin(eff), np.nanmax(eff)
        span = f"1-in-{lo:,.0f}" if round(lo) == round(hi) else f"1-in-{lo:,.0f} to 1-in-{hi:,.0f}"
        points.append(
            f"Its defences are assumed to hold to a 1-in-{design:,.0f} year flood"
            + (" (a national default, not site data)" if source != "portfolio" else "")
            + f". As floods deepen, that height is overtopped by a {span} year flood."
        )
    elif np.isnan(design):
        points.append("No flood defences are assumed here.")
    if float(pf["elevation_m"]) == 0:
        points.append("The site is assumed to sit at ground level (no raised plinth).")

    actions = []
    if source != "portfolio":
        actions.append("Confirm the site's actual flood defence standard (flood_protection_rp).")
    if float(pf["elevation_m"]) == 0:
        actions.append("Confirm the plinth or floor height above surrounding ground (elevation_m).")
    actions.append("Check the coordinates fall on the site, not on a nearby river or shoreline.")
    return {
        "headline": f"{HAZARD_WORDS[hazard].capitalize()} drives this result.",
        "points": points,
        "actions": actions,
    }
