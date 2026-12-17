"""Command-line entry point: ``stresstest PORTFOLIO.csv`` (or ``python -m stresstest``)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

from . import PointCache, load, run
from .config import DEFAULT_CACHE_PATH, FUTURE_YEARS, SCENARIOS
from .credit import TODAY_CLIMATE, credit_metrics, lifetime_credit, portfolio_credit, portfolio_lifetime
from .engine import TOTAL
from .protection import PROTECTION_MODES
from .transition import CARBON_MODELS, MEDIAN, TRANSITION_NAMES


def _pct(v: float) -> str:
    return f"{v:.2f}%"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="stresstest", description="Flood stress test for a portfolio of assets.")
    parser.add_argument("portfolio", type=Path, help="CSV with asset_id, lat, lon, value, asset_type")
    parser.add_argument(
        "--scenario",
        action="append",
        choices=[s for s in SCENARIOS if s != "baseline"],
        help="Scenario(s) to run (default: all)",
    )
    parser.add_argument("--year", action="append", type=int, choices=FUTURE_YEARS, help="Horizon(s) (default: all)")
    parser.add_argument(
        "--protection",
        choices=list(PROTECTION_MODES),
        default="flopros_min",
        help="Default flood protection where the portfolio gives none (default: flopros_min)",
    )
    parser.add_argument(
        "--static-protection",
        action="store_true",
        help="Keep defence return periods fixed under future climate (default: defence heights are fixed)",
    )
    parser.add_argument(
        "--structure-share",
        type=float,
        default=1.0,
        help="Damageable share of value where the portfolio's structure_share is blank (default: 1.0)",
    )
    parser.add_argument(
        "--transition",
        choices=list(TRANSITION_NAMES),
        default="none",
        help="NGFS Phase 5 carbon price scenario for the credit view (default: none)",
    )
    parser.add_argument(
        "--carbon-model",
        choices=list(CARBON_MODELS),
        default=MEDIAN,
        help="NGFS model for carbon prices (default: median of the three models)",
    )
    parser.add_argument("--no-heat", action="store_true", help="Skip the heat indicators")
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE_PATH, help="Hazard point cache (Parquet)")
    parser.add_argument("--out", type=Path, help="Write per-asset results to this CSV")
    args = parser.parse_args(argv)

    portfolio = load(args.portfolio, default_structure_share=args.structure_share)
    cache = PointCache(args.cache)

    def progress(done: int, total: int) -> None:
        if done == total or done % 10 == 0:
            print(f"Fetched hazard data: {done}/{total} datasets", file=sys.stderr, flush=True)

    result = run(
        portfolio,
        cache,
        args.scenario,
        FUTURE_YEARS,  # always every horizon: lifetime credit loss interpolates between them
        protection=args.protection,
        dynamic_protection=not args.static_protection,
        include_heat=not args.no_heat,
        progress=progress,
    )
    if len(result.warnings) <= 5:
        for w in result.warnings:
            print(f"WARNING: {w}", file=sys.stderr)
    else:
        print(
            f"WARNING: {len(result.warnings)} asset/hazard pairs have no flood data at their location "
            "(permanent water or outside the model domain, typically shoreline sites) and are treated as dry. "
            "First: " + "; ".join(w.split(":")[0] for w in result.warnings[:3]) + " ...",
            file=sys.stderr,
        )

    total_value = portfolio["value"].sum()
    print(f"\nPortfolio: {len(portfolio)} assets, total value {total_value:,.0f}")
    print(
        f"Protection: {PROTECTION_MODES[args.protection]}, "
        f"{'static return periods' if args.static_protection else 'defence heights fixed at baseline'}\n"
    )

    shown = {"baseline", *(str(y) for y in (args.year or FUTURE_YEARS))}  # horizons to print
    t = result.totals[result.totals["hazard"] == TOTAL].set_index(["scenario", "horizon", "metric"])
    rows = []
    for scenario, horizon in t.index.droplevel("metric").unique():
        if horizon not in shown:
            continue
        eal = t.loc[(scenario, horizon, "eal")]
        rp100 = t.loc[(scenario, horizon, "loss_rp100")]
        rows.append(
            {
                "scenario": scenario,
                "horizon": horizon,
                "EAL": _pct(eal.central_pct),
                "climate range": f"{_pct(eal.low_pct)} - {_pct(eal.high_pct)}",
                "all-source range": f"{_pct(eal.combined_low_pct)} - {_pct(eal.combined_high_pct)}",
                "1-in-100 (sum)": _pct(rp100.central_pct),
                "EAL under review": _pct(eal.central_under_review / total_value * 100),
            }
        )
    print("Portfolio damage, flood + cyclone wind, % of total value (EAL = expected annual loss)")
    print(pd.DataFrame(rows).to_string(index=False))
    print(
        "\n'1-in-100 (sum)' adds each asset's own 1-in-100 year loss: "
        "an upper bound that assumes they all flood at once."
    )

    s = result.sources[(result.sources["metric"] == "eal") & result.sources["horizon"].isin(shown)]
    last = s.iloc[-1]
    sel = s[(s["scenario"] == last["scenario"]) & (s["horizon"] == last["horizon"])]
    print(f"\nEAL uncertainty by source ({last['scenario']} {last['horizon']}), % of total value")
    print(
        pd.DataFrame(
            {
                "source": sel["source"],
                "low": (sel["low"] / total_value * 100).map(_pct),
                "central": (sel["central"] / total_value * 100).map(_pct),
                "high": (sel["high"] / total_value * 100).map(_pct),
            }
        ).to_string(index=False)
    )

    if result.heat is not None and len(result.heat.totals):
        h = result.heat.totals.set_index(["scenario", "horizon", "metric"])
        print("\nHeat (value-weighted portfolio average; range across climate models)")
        heat_rows = []
        for scenario, horizon in sorted(h.index.droplevel("metric").unique(), key=lambda k: (k[1], k[0])):
            if scenario == "baseline" or horizon not in shown:
                continue
            row = {"scenario": scenario, "horizon": horizon}
            for metric, label in (
                ("work_loss_change_pp", "work hours lost, change (pp)"),
                ("cdd_change_pct", "cooling degree days, change"),
            ):
                if (scenario, horizon, metric) in h.index:
                    r = h.loc[(scenario, horizon, metric)]
                    unit = "pp" if metric.endswith("_pp") else "%"
                    row[label] = f"{r.central:+.1f}{unit} ({r.low:+.1f} to {r.high:+.1f})"
                else:
                    row[label] = "n/a"
            heat_rows.append(row)
        print(pd.DataFrame(heat_rows).to_string(index=False))
        if ("baseline", "baseline", "work_loss_pct") in h.index:
            print(
                f"Work hours lost today: {h.loc[('baseline', 'baseline', 'work_loss_pct')].central:.1f}% "
                "(assumes un-cooled conditions; overstates air-conditioned sites)"
            )

    credit = credit_metrics(result, transition=args.transition, carbon_model=args.carbon_model)
    pc = portfolio_credit(credit, set(result.review["asset_id"])).set_index(["scenario", "horizon"])
    print(
        f"\nCredit (illustrative loan terms; transition: {TRANSITION_NAMES[args.transition]}; flagged assets excluded)"
    )
    credit_rows = [
        {
            "scenario": sc,
            "horizon": hz,
            "outstanding": f"{r.outstanding_share:.0%}",
            "expected credit loss": "repaid" if not r.loans else f"{r.el_bps:.1f} bps",
            "physical cost / yr": f"{r.physical_cost:,.0f}",
            "transition cost / yr": f"{r.transition_cost:,.0f}",
            "1-in-100 DSCR < 1.0x": int(r.event_breaches),
            "LTV > 80%": int(r.ltv_above_80),
        }
        for (sc, hz), r in pc.iterrows()
        if hz in shown
    ]
    print(pd.DataFrame(credit_rows).to_string(index=False))
    excluded = set(result.review["asset_id"])
    loans, _ = lifetime_credit(credit, transition=args.transition, carbon_model=args.carbon_model)
    life = portfolio_lifetime(loans, excluded)
    life["scenario"] = life["scenario"].replace({TODAY_CLIMATE: "today's climate"})
    print("\nLifetime expected credit loss (loans amortise from today to maturity)")
    print(
        pd.DataFrame(
            {
                "scenario": life["scenario"],
                "lifetime EL": life["lifetime_el_bps"].map(lambda v: f"{v:,.0f} bps"),
                "default probability": life["lifetime_pd"].map(lambda v: f"{v:.1%}"),
                "loss": life["lifetime_el"].map(lambda v: f"{v:,.0f}"),
            }
        ).to_string(index=False)
    )

    if len(result.review):
        print(f"\nFlagged for review ({result.review['asset_id'].nunique()} assets):")
        for row in result.review.itertuples(index=False):
            print(f"  {row.asset_id:10s} {row.name}: {row.reason}")

    if args.out:
        result.assets.merge(portfolio[["asset_id", "name", "region", "country"]], on="asset_id").to_csv(
            args.out, index=False
        )
        print(f"\nPer-asset results written to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
