"""Run the offline case study against two bundled ECB curve observations."""

import argparse
import csv
from dataclasses import dataclass
from math import fsum
from pathlib import Path

from .risk import (
    BP,
    KEY_TENORS,
    Portfolio,
    SpotCurve,
    five_year_hedge,
    key_rate_dv01,
    long_end_loss_threshold,
    matched_portfolios,
    parallel_risk,
)

BASE_DATE = "2022-09-22"
REPLAY_DATE = "2022-09-27"
STARTING_NAV = 100_000_000
LOSS_BUDGET = 500_000
CURVE_FILE = Path(__file__).resolve().parents[1] / "data" / "ecb_aaa_spot.csv"


@dataclass(frozen=True)
class Scenario:
    name: str
    curve: SpotCurve
    key_shock_bp: tuple[float, ...]


@dataclass(frozen=True)
class ScenarioResult:
    scenario: str
    portfolio: str
    key_shock_bp: tuple[float, ...]
    unhedged_eur: float
    hedge_eur: float
    hedged_eur: float
    hedged_linear_eur: float | None


@dataclass(frozen=True)
class Experiment:
    curve: SpotCurve
    portfolios: tuple[Portfolio, Portfolio]
    hedged: tuple[Portfolio, ...]
    results: tuple[ScenarioResult, ...]
    loss_threshold_bp: float


def load_curve(date: str) -> SpotCurve:
    with CURVE_FILE.open(newline="", encoding="utf-8") as source:
        observations = {
            int(row["DATA_TYPE_FM"][3:-1]): float(row["OBS_VALUE"]) / 100
            for row in csv.DictReader(source)
            if row["TIME_PERIOD"] == date
        }
    if sorted(observations) != list(range(1, 11)):
        raise ValueError(f"Expected all 1Y–10Y ECB spot rates for {date}.")
    return SpotCurve(tuple(observations[year] for year in range(1, 11)))


def run_experiment() -> Experiment:
    curve = load_curve(BASE_DATE)
    replay = load_curve(REPLAY_DATE)
    portfolios = matched_portfolios(curve, STARTING_NAV)
    hedge = five_year_hedge(parallel_risk(portfolios[0], curve).dv01, curve)
    hedged = tuple(
        Portfolio(portfolio.name, (*portfolio.positions, hedge)) for portfolio in portfolios
    )
    scenarios = [
        Scenario(name, curve.shift(KEY_TENORS, shocks), shocks)
        for name, shocks in (
            ("Parallel +50 bp", (50.0, 50.0, 50.0)),
            ("Steepener", (-40.0, 0.0, 75.0)),
            ("Flattener", (75.0, 0.0, -40.0)),
        )
    ]
    replay_shocks = tuple(
        (replay.rates[year - 1] - curve.rates[year - 1]) / BP for year in KEY_TENORS
    )
    scenarios.append(Scenario("ECB curve replay", replay, replay_shocks))

    hedged_key_rates = tuple(key_rate_dv01(portfolio, curve) for portfolio in hedged)
    results = []
    for scenario in scenarios:
        hedge_pnl = hedge.value(scenario.curve) - hedge.value(curve)
        for portfolio, hedged_portfolio, key_rates in zip(portfolios, hedged, hedged_key_rates):
            # The replay reprices all ten observed tenors. Its 3-node estimate
            # also omits within-bucket shape moves, so leave it out of the comparison.
            linear_pnl = None
            if scenario.name != "ECB curve replay":
                linear_pnl = -fsum(
                    dv01 * shock for dv01, shock in zip(key_rates, scenario.key_shock_bp)
                )
            results.append(ScenarioResult(
                scenario.name, portfolio.name, scenario.key_shock_bp,
                portfolio.pv_change(curve, scenario.curve), hedge_pnl,
                hedged_portfolio.pv_change(curve, scenario.curve), linear_pnl,
            ))

    threshold = long_end_loss_threshold(hedged[1], curve, LOSS_BUDGET)
    return Experiment(curve, portfolios, hedged, tuple(results), threshold)


def euro(value: float) -> str:
    rounded = round(value)
    return f"{'-' if rounded < 0 else ''}€{abs(rounded):,}"


def write_report(experiment: Experiment, output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    with (output / "scenario_pnl.csv").open("w", newline="", encoding="utf-8") as target:
        writer = csv.writer(target, lineterminator="\n")
        writer.writerow([
            "scenario", "portfolio", "shock_2y_bp", "shock_5y_bp", "shock_10y_bp",
            "unhedged_eur", "hedge_eur", "hedged_eur", "hedged_key_rate_estimate_eur",
        ])
        for row in experiment.results:
            writer.writerow([
                row.scenario, row.portfolio, *(f"{shock:.6f}" for shock in row.key_shock_bp),
                f"{row.unhedged_eur:.2f}", f"{row.hedge_eur:.2f}", f"{row.hedged_eur:.2f}",
                "" if row.hedged_linear_eur is None else f"{row.hedged_linear_eur:.2f}",
            ])

    lines = [
        "# Curve risk review", "",
        f"Base curve {BASE_DATE}. Starting NAV {euro(STARTING_NAV)} per portfolio.",
        "Source: ECB statistics. Bond cash flows and stress scenarios are hypothetical.", "",
        "## Exposures", "",
        "| Portfolio | Parallel DV01 | Effective duration | Effective convexity | 2Y DV01 | 5Y DV01 | 10Y DV01 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for portfolio in experiment.portfolios:
        risk = parallel_risk(portfolio, experiment.curve)
        buckets = " | ".join(euro(value) for value in key_rate_dv01(portfolio, experiment.curve))
        lines.append(f"| {portfolio.name} | {euro(risk.dv01)} | {risk.duration:.3f} | {risk.convexity:.2f} | {buckets} |")

    hedge = experiment.hedged[0].positions[-1]
    lines.extend([
        "", f"Both portfolios short {euro(-hedge.face)} face of the {hedge.bond.coupon:.2%} "
        f"five-year hedge bond. Initial short proceeds are {euro(-hedge.value(experiment.curve))}.", "",
        "## Key-rate DV01 after the hedge", "",
        "| Portfolio | 2Y DV01 | 5Y DV01 | 10Y DV01 |",
        "|---|---:|---:|---:|",
    ])
    for portfolio in experiment.hedged:
        buckets = " | ".join(euro(value) for value in key_rate_dv01(portfolio, experiment.curve))
        lines.append(f"| {portfolio.name} | {buckets} |")

    lines.extend([
        "", "## Scenario P&L", "",
        "| Scenario | 2Y / 5Y / 10Y shock | Portfolio | Unhedged | Hedge | Hedged | Hedged key-rate estimate |",
        "|---|---:|---|---:|---:|---:|---:|",
    ])
    for row in experiment.results:
        shocks = " / ".join(f"{shock:+.1f}" for shock in row.key_shock_bp) + " bp"
        estimate = "—" if row.hedged_linear_eur is None else euro(row.hedged_linear_eur)
        lines.append(
            f"| {row.scenario} | {shocks} | {row.portfolio} | {euro(row.unhedged_eur)} | "
            f"{euro(row.hedge_eur)} | {euro(row.hedged_eur)} | {estimate} |"
        )
    lines.extend([
        "",
        f"The replay uses the full observed 1Y–10Y curve on {REPLAY_DATE}. "
        "The table shows the three key tenor moves for context.", "",
        "## Reverse stress", "",
        f"With 2Y and 5Y unchanged, a **+{experiment.loss_threshold_bp:.2f} bp** 10Y bump "
        f"produces a {euro(LOSS_BUDGET)} loss on the hedged barbell "
        f"({LOSS_BUDGET / STARTING_NAV:.2%} of starting NAV).", "",
    ])
    (output / "risk_report.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("build"), help="Report directory")
    args = parser.parse_args()
    write_report(run_experiment(), args.output)
    print(f"Wrote {args.output / 'risk_report.md'} and {args.output / 'scenario_pnl.csv'}.")


if __name__ == "__main__":
    main()
