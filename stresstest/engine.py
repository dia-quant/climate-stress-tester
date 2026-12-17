"""Run the stress test: hazard sampling -> damage -> loss metrics -> uncertainty.

Metrics per asset, hazard, scenario and horizon:

* ``eal``: expected annual loss.
* ``loss_rp100`` / ``loss_rp250``: loss from the 1-in-100 and 1-in-250 year
  flood (zero where defences hold). Portfolio values for these are the *sum*
  of asset event losses, i.e. an upper bound that assumes every asset is hit
  by its own 1-in-100 year flood in the same year. A true portfolio
  probable-maximum-loss needs a spatially correlated event set, which the
  open data does not provide.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .cache import PointCache, ProgressCallback
from .config import FUTURE_YEARS, SCENARIOS
from .damage import CurveVariant, get_curve
from .downtime import MAX_DAYS, downtime_days
from .eal import event_loss, expected_annual_loss
from .hazards import flood_members, sample_members
from .hazards.flood import FLOOD_HAZARDS, RETURN_PERIODS, RIVERINE
from .hazards.wind import RETURN_PERIODS as WIND_RETURN_PERIODS
from .hazards.wind import WIND, damage_fraction, speeds_for_horizon, v_half_for, wind_members
from .heat import HeatResult, run_heat
from .plant_risk import plant_downtime
from .protection import ProtectionMode, effective_protection, protection_table
from .screening import screening
from .uncertainty import BANDS, KEYS, add_total, combine_sources, summarise

MEMBER_KEYS = ["asset_id", "hazard", "scenario", "horizon", "member"]
METRICS = ("eal", "loss_rp100", "loss_rp250", "downtime_days", "downtime_rp100")
METRIC_LABELS = {
    "eal": "Expected annual loss",
    "loss_rp100": "1-in-100 year event loss",
    "loss_rp250": "1-in-250 year event loss",
    "downtime_days": "Expected downtime (days per year)",
    "downtime_rp100": "Downtime in a 1-in-100 year flood (days)",
}
TOTAL = "total"  # all hazards with a damage estimate, summed
NODATA_THRESHOLD = -9000.0  # WRI uses -9999 for permanent water / outside the model domain

# Review thresholds: results beyond these are reported but flagged for a human.
REVIEW_CHRONIC_DAYS = 30.0  # heat + drought downtime, days a year, in any scenario
CHRONIC_DEPTH_M = 0.10  # water at the 2-year event, above floor level, with no defence against it
REVIEW_EAL_PCT = 5.0  # expected annual loss above this % of value in any scenario

# Sensitivity settings: (column prefix, curve variant, protection mode or None for the central mode)
SOURCE_COLUMNS = {
    "climate": ("low", "high"),
    "vulnerability": ("vuln_low", "vuln_high"),
    "protection": ("prot_low", "prot_high"),
}


@dataclass
class StressTestResult:
    portfolio: pd.DataFrame
    protection: pd.DataFrame  # design protection standard per asset and flood type
    depths: pd.DataFrame  # one row per member: depths per return period + effective protection
    members: pd.DataFrame  # metrics per ensemble member (central assumptions)
    assets: pd.DataFrame  # bands per asset, hazard, scenario, horizon, metric
    totals: pd.DataFrame  # portfolio sums of the asset table, with combined range recomputed
    sources: pd.DataFrame  # portfolio uncertainty broken down by source
    review: pd.DataFrame  # assets flagged for manual review, with reasons
    warnings: list[str]
    heat: HeatResult | None = None  # work hours lost and cooling demand
    # Chronic plant downtime (heat output loss, drought), days a year: asset, hazard, scenario, horizon, bands
    chronic: pd.DataFrame | None = None
    # Screening levels for hazards without a damage model (wildfire, hail): see ``screening``
    screening: pd.DataFrame | None = None
    # Flood hazards read at the nearest land cell because the asset's own cell has no data:
    # asset_id, hazard, lat, lon, km (distance moved)
    snapped: pd.DataFrame | None = None


def _portfolio_protection(portfolio: pd.DataFrame) -> pd.DataFrame:
    """Protection taken only from the portfolio's own column."""
    return pd.DataFrame(
        [(a, h, p) for a, p in zip(portfolio["asset_id"], portfolio["flood_protection_rp"]) for h in FLOOD_HAZARDS],
        columns=["asset_id", "hazard", "protection_rp"],
    )


def flood_metrics(
    depths: pd.DataFrame,
    portfolio: pd.DataFrame,
    protection: pd.DataFrame | None = None,
    curve_variant: CurveVariant = "mean",
    dynamic_protection: bool = True,
) -> pd.DataFrame:
    """Loss metrics for each row of a depth table.

    ``depths`` has the member keys plus one column per return period (metres).
    Asset attributes come from ``portfolio``; design protection standards per
    asset and flood type from ``protection`` (default: the portfolio's
    ``flood_protection_rp`` column).
    """
    if protection is None:
        protection = _portfolio_protection(portfolio)
    rp = np.array(RETURN_PERIODS, dtype=float)
    attrs = portfolio.set_index("asset_id")
    df = depths[MEMBER_KEYS].join(
        attrs[["asset_type", "region", "value", "elevation_m", "structure_share"]], on="asset_id"
    )

    raw = depths[list(RETURN_PERIODS)].to_numpy(dtype=float)
    raw = np.where(np.isnan(raw) | (raw < 0), 0.0, raw)  # nodata -> dry (reported by run())
    effective = np.clip(raw - df["elevation_m"].to_numpy(dtype=float)[:, None], 0.0, None)

    frac = np.zeros_like(effective)
    for (asset_type, region), idx in df.groupby(["asset_type", "region"]).indices.items():
        frac[idx] = get_curve(asset_type, region, curve_variant)(effective[idx])
    value = df["value"].to_numpy(dtype=float)
    damageable = value * df["structure_share"].to_numpy(dtype=float)
    losses = frac * damageable[:, None]

    prot = effective_protection(depths, protection, RETURN_PERIODS, dynamic=dynamic_protection)
    eal = np.empty(len(df))
    unprotected = np.isnan(prot)
    eal[unprotected] = expected_annual_loss(rp, losses[unprotected])
    for level in np.unique(prot[~unprotected]):
        sel = prot == level
        eal[sel] = expected_annual_loss(rp, losses[sel], protection_rp=float(level))

    out = df[MEMBER_KEYS].copy()
    out["protection_rp"] = prot
    out["eal"] = eal
    out["loss_rp100"] = event_loss(rp, losses, 100, prot)
    out["loss_rp250"] = event_loss(rp, losses, 250, prot)

    # Business interruption: power plants (assets with a capacity) lose generation while flooded.
    if "capacity_mw" in portfolio.columns:
        is_plant = df["asset_id"].map(attrs["capacity_mw"]).notna().to_numpy()
    else:
        is_plant = np.zeros(len(df), dtype=bool)
    days = np.where(is_plant[:, None], downtime_days(effective), 0.0)
    eal_days = np.empty(len(df))
    eal_days[unprotected] = expected_annual_loss(rp, days[unprotected])
    for level in np.unique(prot[~unprotected]):
        sel = prot == level
        eal_days[sel] = expected_annual_loss(rp, days[sel], protection_rp=float(level))
    out["downtime_days"] = np.minimum(eal_days, MAX_DAYS)
    out["downtime_rp100"] = event_loss(rp, days, 100, prot)
    return out


def _central_only(members: pd.DataFrame) -> pd.Series:
    """Central band of every asset/hazard/metric, including the flood total."""
    return add_total(summarise(members, METRICS), name=TOTAL).set_index(KEYS)["central"]


GRID_DEG = 1 / 120  # Aqueduct Floods grid: 30 arc-seconds, about 0.9 km
SNAP_MAX_CELLS = 5  # search up to five cells (about 5 km) for the nearest land cell
SNAP_COLUMNS = ["asset_id", "hazard", "lat", "lon", "km"]


def _no_snaps() -> pd.DataFrame:
    return pd.DataFrame(columns=SNAP_COLUMNS)


def _is_nodata(values: pd.Series) -> bool:
    v = values.to_numpy(dtype=float)
    return bool(np.isnan(v).all() or (v < NODATA_THRESHOLD).any())


def _km(lat0: float, lon0: float, lat1: float, lon1: float) -> float:
    dy = (lat1 - lat0) * 111.0
    dx = (lon1 - lon0) * 111.0 * np.cos(np.radians(lat0))
    return float(np.hypot(dx, dy))


def snap_to_land(
    cache: PointCache, portfolio: pd.DataFrame, members, progress: ProgressCallback | None = None
) -> pd.DataFrame:
    """Nearest cell with flood data, for assets whose own cell has none (water or outside the model).

    At ~1 km resolution a plant on a shore or riverbank often falls on a cell the flood model marks as
    permanent water, and would otherwise be treated as dry. For each flood type, the cells around such an
    asset are searched ring by ring, up to ``SNAP_MAX_CELLS``, and the nearest one with data in today's map
    is used for that flood type in every scenario. Assets with no land cell in range stay dry and are
    reported.
    """
    rows = []
    for hazard in FLOOD_HAZARDS:
        base = [m for m in members if m.hazard == hazard and m.scenario == "baseline"]
        if not base:
            continue
        ds = base[0].dataset
        cache.ensure([ds], portfolio["lat"], portfolio["lon"], progress=progress)
        here = cache.lookup([ds], portfolio["lat"], portfolio["lon"])
        lat_r, lon_r = PointCache._round(portfolio["lat"]), PointCache._round(portfolio["lon"])
        by_point = {k: g["value"] for k, g in here.groupby(["lat", "lon"])}
        need = [
            (a, la, lo, rla, rlo)
            for a, la, lo, rla, rlo in zip(portfolio["asset_id"], portfolio["lat"], portfolio["lon"], lat_r, lon_r)
            if (rla, rlo) not in by_point or _is_nodata(by_point[(rla, rlo)])
        ]
        if not need:
            continue
        offsets = sorted(
            [
                (i, j)
                for i in range(-SNAP_MAX_CELLS, SNAP_MAX_CELLS + 1)
                for j in range(-SNAP_MAX_CELLS, SNAP_MAX_CELLS + 1)
                if (i, j) != (0, 0)
            ],
            key=lambda o: o[0] ** 2 + o[1] ** 2,
        )
        cand = [(a, la + i * GRID_DEG, lo + j * GRID_DEG) for a, la, lo, _, _ in need for i, j in offsets]
        c_lat = pd.Series([c[1] for c in cand])
        c_lon = pd.Series([c[2] for c in cand])
        cache.ensure([ds], c_lat, c_lon, progress=progress)
        found = cache.lookup([ds], c_lat, c_lon)
        valid = {k for k, g in found.groupby(["lat", "lon"]) if not _is_nodata(g["value"])}
        for a, la, lo, _, _ in need:
            for i, j in offsets:
                p = (la + i * GRID_DEG, lo + j * GRID_DEG)
                key = tuple(PointCache._round([p[0]])) + tuple(PointCache._round([p[1]]))
                if key in valid:
                    rows.append((a, hazard, p[0], p[1], _km(la, lo, *p)))
                    break
    return pd.DataFrame(rows, columns=SNAP_COLUMNS) if rows else _no_snaps()


def _sample_with_snaps(
    cache: PointCache, members, portfolio: pd.DataFrame, snapped: pd.DataFrame, progress
) -> pd.DataFrame:
    """Sample flood members, reading snapped assets at their land cell for that flood type."""
    frames = []
    for hazard in {m.hazard for m in members}:
        group = [m for m in members if m.hazard == hazard]
        pf = portfolio
        moves = snapped[snapped["hazard"] == hazard].set_index("asset_id")
        if len(moves):
            pf = portfolio.copy()
            sel = pf["asset_id"].isin(moves.index)
            pf.loc[sel, "lat"] = pf.loc[sel, "asset_id"].map(moves["lat"]).to_numpy()
            pf.loc[sel, "lon"] = pf.loc[sel, "asset_id"].map(moves["lon"]).to_numpy()
        frames.append(sample_members(cache, group, pf, progress=progress))
    return pd.concat(frames, ignore_index=True)


def snap_notes(snapped: pd.DataFrame, portfolio: pd.DataFrame) -> list[str]:
    names = portfolio.set_index("asset_id")["name"]
    return [
        f"{names.get(a, a)} ({a}): {h.replace('_', ' ')} read at the nearest land cell, {km:.1f} km away "
        "(its own cell is water in the flood map)."
        for a, h, km in snapped[["asset_id", "hazard", "km"]].itertuples(index=False)
    ]


def nodata_warnings(depths: pd.DataFrame, portfolio: pd.DataFrame) -> list[str]:
    """Flag assets whose location has no flood data (water or out of domain)."""
    rp_cols = list(RETURN_PERIODS)
    nodata = depths[rp_cols].isna().all(axis=1) | (depths[rp_cols] < NODATA_THRESHOLD).any(axis=1)
    flagged = depths.loc[nodata, ["asset_id", "hazard"]].drop_duplicates()
    names = portfolio.set_index("asset_id")["name"]
    return [
        f"{names.get(a, a)} ({a}): no {h.replace('_', ' ')} data at this location "
        "(permanent water or outside the model domain); treated as dry. Check the coordinates."
        for a, h in flagged.itertuples(index=False)
    ]


def review_flags(
    depths: pd.DataFrame, members: pd.DataFrame, assets: pd.DataFrame, portfolio: pd.DataFrame
) -> pd.DataFrame:
    """Assets whose results should not be used without a human look.

    * Chronic flooding: water above floor level in the baseline 2-year flood
      with no defence against it. Either the point is mislocated (e.g. in a
      river channel) or the site is already flooded most years; in both cases
      an annual-loss figure is not meaningful.
    * Implausibly high EAL: above REVIEW_EAL_PCT of value per year in any
      scenario. A standing asset rarely loses that much every year.
    """
    elevation = portfolio.set_index("asset_id")["elevation_m"]
    base = depths[depths["scenario"] == "baseline"].merge(members[MEMBER_KEYS + ["protection_rp"]], on=MEMBER_KEYS)
    depth_rp2 = np.nan_to_num(base[RETURN_PERIODS[0]].to_numpy(dtype=float), nan=0.0)
    above_floor = depth_rp2 - base["asset_id"].map(elevation).to_numpy(dtype=float)
    undefended = ~(base["protection_rp"].to_numpy(dtype=float) > RETURN_PERIODS[0])
    chronic = base[(above_floor > CHRONIC_DEPTH_M) & undefended]

    rows = [
        (a, f"chronic {h.replace('_', ' ')}: {d:.2f} m in the baseline 2-year flood with no defence")
        for a, h, d in zip(chronic["asset_id"], chronic["hazard"], chronic[RETURN_PERIODS[0]])
    ]
    eal = assets[(assets["hazard"] == TOTAL) & (assets["metric"] == "eal")]
    worst = eal.groupby("asset_id")["central_pct"].max()
    rows += [
        (a, f"expected annual loss up to {pct:.1f}% of value per year (threshold {REVIEW_EAL_PCT:g}%)")
        for a, pct in worst[worst > REVIEW_EAL_PCT].items()
    ]
    review = pd.DataFrame(rows, columns=["asset_id", "reason"])
    review["name"] = review["asset_id"].map(portfolio.set_index("asset_id")["name"])
    return review[["asset_id", "name", "reason"]]


def wind_metrics(
    cache: PointCache,
    portfolio: pd.DataFrame,
    scenarios: list[str] | None,
    years: tuple[int, ...],
    progress: ProgressCallback | None = None,
    variant: str = "mean",
) -> pd.DataFrame:
    """Tropical cyclone wind loss metrics per asset, scenario and horizon (see ``hazards.wind``)."""
    ids = [sid for sid in (scenarios or list(SCENARIOS)) if sid != "baseline"]
    samples = sample_members(cache, wind_members(ids), portfolio, progress=progress)
    speeds = samples.pivot_table(index=["asset_id", "scenario"], columns="idx", values="value", aggfunc="first")
    rp = np.array(WIND_RETURN_PERIODS, dtype=float)
    attrs = portfolio.set_index("asset_id")
    rows = []

    def add(asset_id: str, scenario: str, horizon: str, speed: np.ndarray, v_half: float, damageable: float) -> None:
        loss = damage_fraction(speed, v_half) * damageable
        rows.append(
            {
                "asset_id": asset_id,
                "hazard": WIND,
                "scenario": scenario,
                "horizon": horizon,
                "member": "IRIS",
                "protection_rp": np.nan,
                "eal": float(expected_annual_loss(rp, loss)),
                "loss_rp100": float(event_loss(rp, loss, 100)),
                "loss_rp250": float(event_loss(rp, loss, 250)),
                "downtime_days": 0.0,
                "downtime_rp100": 0.0,
            }
        )

    for asset_id in attrs.index:
        # No cyclone activity at the point (empty cells): zero wind loss, recorded explicitly.
        no_wind = np.zeros(len(rp))
        base = (
            speeds.loc[(asset_id, "baseline")].to_numpy(dtype=float)
            if (asset_id, "baseline") in speeds.index
            else no_wind
        )
        v_half, _ = v_half_for(attrs.at[asset_id, "country"], variant)
        damageable = float(attrs.at[asset_id, "value"] * attrs.at[asset_id, "structure_share"])
        add(asset_id, "baseline", "baseline", np.nan_to_num(base), v_half, damageable)
        for sid in ids:
            fut = speeds.loc[(asset_id, sid)].to_numpy(dtype=float) if (asset_id, sid) in speeds.index else base
            for year in years:
                add(asset_id, sid, str(year), speeds_for_horizon(base, fut, year), v_half, damageable)
    columns = [*MEMBER_KEYS, "protection_rp", *METRICS]
    return pd.DataFrame(rows, columns=columns)


def chronic_review(chronic: pd.DataFrame | None, portfolio: pd.DataFrame) -> pd.DataFrame:
    """Flag plants whose heat + drought downtime looks implausible (usually drought in a desert)."""
    cols = ["asset_id", "name", "reason"]
    if chronic is None or chronic.empty:
        return pd.DataFrame(columns=cols)
    total = chronic.groupby(["asset_id", "scenario", "horizon"])["central"].sum().groupby("asset_id").max()
    worst = total[total > REVIEW_CHRONIC_DAYS]
    names = portfolio.set_index("asset_id")["name"]
    return pd.DataFrame(
        [
            (
                a,
                names.get(a, a),
                f"heat and drought downtime up to {d:.0f} days a year (threshold {REVIEW_CHRONIC_DAYS:g}); the drought "
                "index is unreliable in very dry regions: check the plant's cooling water source",
            )
            for a, d in worst.items()
        ],
        columns=cols,
    )


def delta_correct_riverine(depths: pd.DataFrame, first_horizon: str) -> pd.DataFrame:
    """Put riverine futures on the same footing as today's observed-weather baseline.

    Aqueduct's riverine baseline is driven by observed weather (WATCH, 1980) but
    its futures come from five climate models with no historical run of their
    own, so "today versus 2030" mixes model bias with climate change: at many
    sites the models start out drier or wetter than the observed baseline, and
    the raw numbers show risk falling sharply by 2030. The standard fix is the
    change-factor (delta) method: future depth = baseline depth + the model's own
    change in depth since its first horizon, for each return period, floored at
    zero and kept rising with return period. Every model therefore starts from
    today's baseline in 2030; changes from 1980 to 2030 cannot be separated from
    model bias with this data and are taken as zero.
    """
    rp_cols = [c for c in depths.columns if c not in MEMBER_KEYS]
    riv = depths["hazard"] == RIVERINE
    base = depths[riv & (depths["scenario"] == "baseline")].set_index("asset_id")[rp_cols]
    future = depths[riv & (depths["scenario"] != "baseline")]
    if base.empty or future.empty:
        return depths
    first = future[future["horizon"] == first_horizon].set_index(["asset_id", "scenario", "member"])[rp_cols]
    keys = pd.MultiIndex.from_frame(future[["asset_id", "scenario", "member"]])
    anchor = first.reindex(keys).to_numpy()
    observed = base.reindex(future["asset_id"]).to_numpy()
    raw = future[rp_cols].to_numpy()
    corrected = np.maximum.accumulate(np.clip(observed + raw - anchor, 0.0, None), axis=1)
    usable = ~(np.isnan(anchor).any(axis=1) | np.isnan(observed).any(axis=1))
    out = depths.copy()
    out.loc[future.index[usable], rp_cols] = corrected[usable]
    return out


def run(
    portfolio: pd.DataFrame,
    cache: PointCache,
    scenarios: list[str] | None = None,
    years: tuple[int, ...] = FUTURE_YEARS,
    protection: ProtectionMode = "flopros_min",
    dynamic_protection: bool = True,
    include_heat: bool = True,
    include_chronic: bool = True,
    include_wind: bool = True,
    include_screening: bool = True,
    riverine_delta: bool = True,
    snap_to_land_cells: bool = True,
    progress: ProgressCallback | None = None,
) -> StressTestResult:
    """Run the flood stress test for a validated portfolio.

    The earliest horizon (2030) is always computed: riverine defences are
    anchored to it (see ``protection.PROTECTION_ANCHOR``), and with
    ``riverine_delta`` riverine depths are measured as each model's change from it
    (see ``delta_correct_riverine``).
    """
    years = tuple(sorted({*years, min(FUTURE_YEARS)}))
    members = flood_members(scenarios, years)
    snapped = snap_to_land(cache, portfolio, members, progress) if snap_to_land_cells else _no_snaps()
    samples = _sample_with_snaps(cache, members, portfolio, snapped, progress)
    depths = samples.pivot_table(index=MEMBER_KEYS, columns="idx", values="value", aggfunc="first")
    depths.columns = [RETURN_PERIODS[int(i)] for i in depths.columns]
    depths = depths.reset_index()
    if riverine_delta:
        depths = delta_correct_riverine(depths, f"{min(years)}")

    prot = protection_table(cache, portfolio, protection)
    wind = (
        {v: wind_metrics(cache, portfolio, scenarios, years, progress, v) for v in ("mean", "low", "high")}
        if include_wind
        else None
    )

    def metrics(prot_table: pd.DataFrame, variant: CurveVariant = "mean") -> pd.DataFrame:
        flood = flood_metrics(depths, portfolio, prot_table, variant, dynamic_protection)
        if wind is None or wind[variant].empty:
            return flood
        return pd.concat([flood, wind[variant]], ignore_index=True)

    # Central assumptions, climate band from the ensemble.
    member_metrics = metrics(prot)
    assets = add_total(summarise(member_metrics, METRICS), name=TOTAL)

    # One-at-a-time sensitivities for the other sources.
    idx = assets.set_index(KEYS).index
    assets["vuln_low"] = _central_only(metrics(prot, "low")).reindex(idx).to_numpy()
    assets["vuln_high"] = _central_only(metrics(prot, "high")).reindex(idx).to_numpy()
    if protection == "none":
        # No defences is already the worst case; the band runs down to the FLOPROS maximum.
        prot_low, prot_high = protection_table(cache, portfolio, "flopros_max"), prot
    else:
        prot_low = protection_table(cache, portfolio, "flopros_max")
        prot_high = protection_table(cache, portfolio, "flopros_min")
    assets["prot_low"] = _central_only(metrics(prot_low)).reindex(idx).to_numpy()
    assets["prot_high"] = _central_only(metrics(prot_high)).reindex(idx).to_numpy()
    _cap_totals(assets, portfolio)
    _add_combined(assets)

    values = portfolio.set_index("asset_id")["value"]
    _add_pct(assets, assets["asset_id"].map(values))

    review = review_flags(depths, member_metrics, assets, portfolio)
    chronic = plant_downtime(cache, portfolio, scenarios, years, progress=progress) if include_chronic else None
    review = pd.concat([review, chronic_review(chronic, portfolio)], ignore_index=True)
    value_cols = [c for c in assets.columns if c not in KEYS and not c.endswith("_pct")]
    totals = assets.groupby(["hazard", "scenario", "horizon", "metric"], as_index=False, sort=False)[value_cols].sum()
    _add_combined(totals)  # recombine at portfolio level rather than summing asset quadratures
    flagged = assets[assets["asset_id"].isin(review["asset_id"])]
    flagged_central = flagged.groupby(["hazard", "scenario", "horizon", "metric"])["central"].sum()
    totals["central_under_review"] = (
        totals.set_index(["hazard", "scenario", "horizon", "metric"]).index.map(flagged_central).fillna(0.0).to_numpy()
    )
    _add_pct(totals, values.sum())

    depths = depths.merge(member_metrics[MEMBER_KEYS + ["protection_rp"]], on=MEMBER_KEYS)
    heat = run_heat(portfolio, cache, scenarios, years, progress=progress) if include_heat else None
    return StressTestResult(
        portfolio,
        prot,
        depths,
        member_metrics,
        assets,
        totals,
        _source_table(totals),
        review,
        nodata_warnings(depths, portfolio) + snap_notes(snapped, portfolio),
        heat,
        chronic,
        screening(cache, portfolio, progress=progress) if include_screening else None,
        snapped,
    )


MONEY_METRICS = ("eal", "loss_rp100", "loss_rp250")
DOWNTIME_METRICS = ("downtime_days", "downtime_rp100")


def _cap_totals(assets: pd.DataFrame, portfolio: pd.DataFrame) -> None:
    """Keep all-hazard totals physically possible.

    Summing each hazard's 1-in-100 year loss treats the events as striking in the same year, which can
    add up to more than the asset. An asset cannot lose more than its damageable value, nor be offline
    more than 365 days a year.
    """
    attrs = portfolio.set_index("asset_id")
    damageable = (attrs["value"] * attrs["structure_share"]).astype(float)
    band_cols = [
        c for c in ("low", "central", "high", "vuln_low", "vuln_high", "prot_low", "prot_high") if c in assets.columns
    ]
    is_total = assets["hazard"] == TOTAL
    money = is_total & assets["metric"].isin(MONEY_METRICS)
    cap = assets.loc[money, "asset_id"].map(damageable).to_numpy()[:, None]
    assets.loc[money, band_cols] = np.minimum(assets.loc[money, band_cols].to_numpy(dtype=float), cap)
    days = is_total & assets["metric"].isin(DOWNTIME_METRICS)
    assets.loc[days, band_cols] = assets.loc[days, band_cols].clip(upper=365.0)


def _add_combined(df: pd.DataFrame) -> None:
    sources = [(df[lo], df[hi]) for lo, hi in SOURCE_COLUMNS.values()]
    low, high = combine_sources(df["central"].to_numpy(), [(a.to_numpy(), b.to_numpy()) for a, b in sources])
    df["combined_low"] = np.clip(low, 0, None)
    df["combined_high"] = high


def _add_pct(df: pd.DataFrame, denominator) -> None:
    for col in [*BANDS, "combined_low", "combined_high"]:
        df[f"{col}_pct"] = df[col] / denominator * 100


def _source_table(totals: pd.DataFrame) -> pd.DataFrame:
    """Portfolio uncertainty by source for the flood total."""
    t = totals[totals["hazard"] == TOTAL]
    frames = []
    for source, (lo, hi) in {**SOURCE_COLUMNS, "combined": ("combined_low", "combined_high")}.items():
        f = t[["scenario", "horizon", "metric", "central"]].copy()
        f["source"] = source
        f["low"] = np.minimum(t[lo], t[hi]).to_numpy()
        f["high"] = np.maximum(t[lo], t[hi]).to_numpy()
        frames.append(f)
    out = pd.concat(frames, ignore_index=True)
    out["width"] = out["high"] - out["low"]
    return out[["scenario", "horizon", "metric", "source", "low", "central", "high", "width"]]
