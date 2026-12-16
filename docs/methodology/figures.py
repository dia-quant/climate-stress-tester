"""Figures for the methodology paper, computed from the engine and the committed hazard cache.

python docs/methodology/figures.py      # writes docs/methodology/fig/*.svg
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from stresstest import PointCache, load, run  # noqa: E402
from stresstest.config import REPO_ROOT  # noqa: E402
from stresstest.credit import CreditAssumptions, credit_metrics  # noqa: E402
from stresstest.damage import get_curve  # noqa: E402
from stresstest.downtime import DAYS, DEPTH_M  # noqa: E402
from stresstest.eal import expected_annual_loss  # noqa: E402
from stresstest.hazards.flood import RETURN_PERIODS  # noqa: E402
from stresstest.hazards.wind import damage_fraction, v_half_for  # noqa: E402
from stresstest.plant_risk import AIR_CURVES  # noqa: E402

OUT = Path(__file__).resolve().parent / "fig"
EXAMPLE = "IND0000412"  # Simhadri, 2,000 MW coal, near Visakhapatnam

INK, MUTED, GRID = "#1d1d1b", "#6b6862", "#dcd8cf"
TODAY, FUTURE = "#8a8680", "#d0603f"  # grey for today, SSP5-8.5 terracotta (validated app palette)
RIVER, WIND = "#6f9e3a", "#8e4f9e"

plt.rcParams.update(
    {
        "font.family": "Inter",
        "font.size": 8.5,
        "axes.edgecolor": MUTED,
        "axes.labelcolor": INK,
        "axes.linewidth": 0.6,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "xtick.major.width": 0.6,
        "ytick.major.width": 0.6,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.color": GRID,
        "grid.linewidth": 0.5,
        "svg.fonttype": "none",
        "figure.facecolor": "none",
        "axes.facecolor": "none",
        "lines.linewidth": 2,
    }
)


def save(fig, name: str) -> None:
    fig.tight_layout()
    fig.savefig(OUT / f"{name}.svg", bbox_inches="tight", transparent=True)
    plt.close(fig)


def main() -> None:
    OUT.mkdir(exist_ok=True)
    pf = load(REPO_ROOT / "data" / "portfolios" / "india_thermal_power_fleet.csv")
    result = run(pf, PointCache())
    asset = pf.set_index("asset_id").loc[EXAMPLE]
    rp = np.array(RETURN_PERIODS, dtype=float)
    d = result.depths
    riv = d[(d["asset_id"] == EXAMPLE) & (d["hazard"] == "riverine_flood")]
    today = riv[riv["scenario"] == "baseline"][list(RETURN_PERIODS)].to_numpy(float)[0]
    fut_rows = riv[(riv["scenario"] == "ssp585") & (riv["horizon"] == "2080")]
    fut = fut_rows[list(RETURN_PERIODS)].to_numpy(float)
    fut_median = np.median(fut, axis=0)
    prot = float(result.protection.set_index(["asset_id", "hazard"]).at[(EXAMPLE, "riverine_flood"), "protection_rp"])

    # 1. Depth vs return period, today vs 2080, with the defence height.
    design = float(np.interp(np.log(prot), np.log(rp), today))
    fig, ax = plt.subplots(figsize=(6.2, 2.9))
    for row in fut:
        ax.plot(rp, row, color=FUTURE, alpha=0.25, linewidth=1)
    ax.plot(rp, today, color=TODAY, marker="o", markersize=4, label="Today (observed-weather baseline)")
    ax.plot(rp, fut_median, color=FUTURE, marker="o", markersize=4, label="SSP5-8.5, 2080 (median of 5 models)")
    ax.axhline(design, color=INK, linewidth=0.8, linestyle=(0, (4, 3)))
    ax.text(
        2.1, design + 0.03, f"Defence height: today's {prot:.0f}-year flood ({design:.2f} m)", color=INK, fontsize=8
    )
    ax.set_xscale("log")
    ax.set_xticks(rp, [f"{int(x)}" for x in rp])
    ax.minorticks_off()
    ax.set_xlabel("Return period (years, log scale)")
    ax.set_ylabel("Flood depth at the plant (m)")
    ax.legend(frameon=False, loc="upper left", fontsize=8)
    ax.text(rp[-1], fut[:, -1].max() + 0.02, "faint lines: individual models", color=MUTED, fontsize=7, ha="right")
    save(fig, "depth_curve")

    # 2. Loss-exceedance curve and EAL (today), defences cutting off frequent events.
    curve = get_curve(asset["asset_type"], asset["region"])
    damageable = float(asset["value"] * asset["structure_share"])
    loss = curve(today) * damageable / 1e6
    p = 1 / rp
    fig, ax = plt.subplots(figsize=(6.2, 2.7))
    cut_loss = float(np.interp(np.log(prot), np.log(rp), loss))
    keep = rp >= prot
    pp = np.concatenate([[1 / prot], p[keep]])
    ll = np.concatenate([[cut_loss], loss[keep]])
    ax.fill_between(np.concatenate([pp, [0]]), np.concatenate([ll, [ll[-1]]]), color=RIVER, alpha=0.25, linewidth=0)
    ax.plot(p, loss, color=MUTED, linewidth=1, linestyle=(0, (3, 2)))
    ax.plot(np.concatenate([pp, [0]]), np.concatenate([ll, [ll[-1]]]), color=RIVER, linewidth=2)
    ax.axvline(1 / prot, color=INK, linewidth=0.8, linestyle=(0, (4, 3)))
    eal = float(expected_annual_loss(rp, loss, protection_rp=prot))
    ax.annotate(
        f"Shaded area = EAL ≈ USD {eal:.1f}M a year",
        xy=(0.008, ll[-1] * 0.55),
        xytext=(0.09, ll[-1] * 0.8),
        color=INK,
        fontsize=8,
        arrowprops={"arrowstyle": "-", "color": INK, "linewidth": 0.7},
    )
    ax.annotate(
        f"defences hold against every flood up to the {prot:.0f}-year event (right of the dashed line)",
        xy=(1 / prot, ll[-1] * 1.0),
        xytext=(0.09, ll[-1] * 1.0),
        color=MUTED,
        fontsize=7.5,
        va="center",
        arrowprops={"arrowstyle": "-", "color": MUTED, "linewidth": 0.7},
    )
    ax.text(0.30, loss[2] * 1.05, "loss without defences", color=MUTED, fontsize=7.5)
    ax.set_xlim(0, 0.52)
    ax.set_xlabel("Annual exceedance probability (1 / return period)")
    ax.set_ylabel("Loss in that event (USD M)")
    save(fig, "loss_exceedance")

    # 3. JRC depth-damage curve with ±1 sd.
    fig, ax = plt.subplots(figsize=(6.2, 2.5))
    depths = np.linspace(0, 6, 121)
    lo, mid, hi = (get_curve(asset["asset_type"], asset["region"], v)(depths) for v in ("low", "mean", "high"))
    ax.fill_between(depths, lo, hi, color=GRID, alpha=0.8, linewidth=0)
    ax.plot(depths, mid, color=INK)
    ax.text(2.2, 0.62, "mean curve", color=INK, fontsize=8)
    ax.text(0.55, 0.88, "± 1 standard deviation", color=MUTED, fontsize=8)
    ax.set_xlabel("Water depth above floor level (m)")
    ax.set_ylabel("Share of value damaged")
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    save(fig, "damage_curve")

    # 4. Cyclone wind damage function, North Indian Ocean basin, two calibrations.
    v = np.linspace(20, 90, 141)
    vb, basin = v_half_for(asset["country"], "mean")
    vc, _ = v_half_for(asset["country"], "low")
    fig, ax = plt.subplots(figsize=(6.2, 2.5))
    ax.plot(v, damage_fraction(v, vb), color=WIND)
    ax.plot(v, damage_fraction(v, vc), color=WIND, linewidth=1.2, linestyle=(0, (4, 2)))
    ax.axvline(25.7, color=MUTED, linewidth=0.8, linestyle=(0, (2, 2)))
    ax.text(26.5, 0.9, "no damage below 25.7 m/s", color=MUTED, fontsize=7.5)
    ax.text(31, 0.62, f"central: half damage at {vb:.1f} m/s", color=INK, fontsize=8)
    ax.text(89, 0.18, f"milder calibration (dashed):\nhalf damage at {vc:.1f} m/s", color=MUTED, fontsize=8, ha="right")
    ax.set_xlabel("Peak sustained wind speed (m/s)")
    ax.set_ylabel("Share of value damaged")
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    save(fig, "wind_curve")

    # 5. Flood downtime curve and heat derating curves, side by side (separate axes).
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(6.4, 2.4))
    a1.plot(DEPTH_M, DAYS, color=RIVER, marker="o", markersize=3.5)
    a1.set_xlabel("Flood depth above floor (m)")
    a1.set_ylabel("Days of lost generation")
    a1.set_title("Flood downtime (WRI)", fontsize=8.5, loc="left", color=INK)
    for kind, colour in (("gas", INK), ("steam", MUTED)):
        x, y = AIR_CURVES[kind]
        keep = x <= 50
        a2.plot(x[keep], y[keep], color=colour, marker="o", markersize=3.5)
    a2.text(14, 0.72, "gas turbine", color=INK, fontsize=8)
    a2.text(33, 0.06, "steam unit", color=MUTED, fontsize=8)
    a2.set_xlabel("°C above design temperature")
    a2.set_ylabel("Share of output lost")
    a2.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    a2.set_title("Hot-air derating (WRI)", fontsize=8.5, loc="left", color=INK)
    save(fig, "plant_curves")

    # 6. Cash-flow waterfall for the example loan, SSP5-8.5 2080 with NGFS Current Policies.
    c = credit_metrics(result, CreditAssumptions(), transition="current_policies").set_index(
        ["asset_id", "scenario", "horizon"]
    )
    for key, name in (
        ((EXAMPLE, "baseline", "baseline"), "waterfall_today"),
        ((EXAMPLE, "ssp585", "2080"), "waterfall_2080"),
    ):
        r = c.loc[key]
        steps = [
            ("EBITDA", r["ebitda"]),
            ("Flood & wind\ndamage", -(r["climate_cost"] - r["bi_loss"])),
            ("Lost\ngeneration", -r["bi_loss"]),
            ("Carbon cost", -r["transition_cost"]),
        ]
        fig, ax = plt.subplots(figsize=(6.2, 2.5))
        level = 0.0
        for i, (label, val) in enumerate(steps):
            bottom = level if val < 0 else 0
            height = abs(val) / 1e6
            ax.bar(i, height, bottom=(level + val) / 1e6 if val < 0 else 0, color=INK if i == 0 else FUTURE, width=0.6)
            text = f"{val / 1e6:,.1f}" if i == 0 else ("none" if abs(val) < 5e4 else f"{val / 1e6:+,.1f}")
            ax.text(i, (level + max(val, 0)) / 1e6 + 4, text, ha="center", fontsize=8)
            level += val
            del bottom
        ax.bar(len(steps), level / 1e6, color=MUTED, width=0.6)
        ax.text(len(steps), level / 1e6 + 4, f"{level / 1e6:,.1f}", ha="center", fontsize=8)
        ax.axhline(r["debt_service"] / 1e6, color=INK, linewidth=0.9, linestyle=(0, (4, 3)))
        ax.text(
            len(steps) + 0.4,
            r["debt_service"] / 1e6,
            f" debt service\n {r['debt_service'] / 1e6:,.1f}",
            ha="left",
            va="center",
            fontsize=8,
            color=INK,
            clip_on=False,
        )
        ax.set_xlim(-0.5, len(steps) + 0.4)
        ax.set_xticks(range(len(steps) + 1), [s for s, _ in steps] + ["Left for\ndebt service"])
        ax.set_ylabel("USD M a year")
        ax.set_ylim(0, r["ebitda"] / 1e6 * 1.15)
        ax.grid(axis="x", visible=False)
        save(fig, name)
    print(f"Figures written to {OUT}")


if __name__ == "__main__":
    main()
