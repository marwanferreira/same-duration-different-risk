"""Walk-forward hedge and VaR evaluation on daily ECB spot curves."""

import argparse
import csv
from dataclasses import astuple, dataclass, fields
from datetime import date
from math import ceil, erfc, expm1, fsum, log, sqrt
from pathlib import Path
from statistics import NormalDist, mean, median, stdev

from .experiment import STARTING_NAV, euro
from .hedges import gross_hedge_value, hedge_policies, hedge_turnover_value
from .market_data import HISTORY, TENORS, load_curves
from .risk import BP, KEY_TENORS, Portfolio, SpotCurve, key_rate_dv01, matched_portfolios

LOOKBACK = 250
CONFIDENCE = 0.975
EWMA_DECAY = 0.94
TEST_START = date(2020, 1, 1)
NORMAL = NormalDist()
Z = NORMAL.inv_cdf(CONFIDENCE)
WINDOWS = {
    "Full evaluation": (TEST_START, date(2025, 12, 31)),
    "COVID shock window": (date(2020, 2, 24), date(2020, 4, 30)),
    "2022 rates sell-off": (date(2022, 1, 1), date(2022, 12, 31)),
}


@dataclass(frozen=True)
class Session:
    as_of: date
    realized_on: date
    base: SpotCurve
    realized: SpotCurve
    prior_shocks: list[tuple[float, ...]]


@dataclass(frozen=True)
class Observation:
    as_of: date
    realized_on: date
    strategy: str
    pnl_eur: float
    linear_key_rate_eur: float
    nonlinear_pnl_eur: float
    within_bucket_pnl_eur: float
    gross_hedge_nav_ratio: float
    hedge_turnover_nav_ratio: float
    historical_var_eur: float
    historical_es_eur: float
    ewma_var_eur: float
    ewma_es_eur: float


def discount_changes(base: SpotCurve, shocked: SpotCurve) -> tuple[float, ...]:
    """Exact per-tenor change in the discount factor, relative to its base."""
    return tuple(
        expm1(-year * (after - before))
        for year, before, after in zip(TENORS, base.rates, shocked.rates)
    )


def discounted_cashflows(portfolio: Portfolio, curve: SpotCurve) -> tuple[float, ...]:
    payments = [0.0] * len(TENORS)
    for holding in portfolio.positions:
        for index, cashflow in enumerate(holding.bond.cashflows()):
            payments[index] += holding.face * cashflow
    return tuple(payment * curve.discount(year) for year, payment in zip(TENORS, payments))


def shock_pnl(base_pvs: tuple[float, ...], changes: tuple[float, ...]) -> float:
    # Factoring out base PV lets every forecast reuse exact discount shocks
    # across dates and portfolios, including the effect of large moves.
    return sum(pv * change for pv, change in zip(base_pvs, changes))


def historical_tail(losses: list[float], confidence: float) -> tuple[float, float]:
    ordered = sorted(losses)
    count = len(ordered)
    var = ordered[ceil(confidence * count) - 1]
    tail_count = (1 - confidence) * count
    whole = int(tail_count)
    fraction = tail_count - whole
    tail_total = sum(ordered[count - whole:]) + fraction * ordered[count - whole - 1]
    return var, tail_total / tail_count


def ewma_weights(size: int) -> tuple[float, ...]:
    weights = tuple(EWMA_DECAY**lag for lag in reversed(range(size)))
    total = sum(weights)
    return tuple(weight / total for weight in weights)


def _xlogy(x: float, y: float) -> float:
    return 0.0 if x == 0 else x * log(y)


def kupiec_pof(hits: list[bool], level: float = CONFIDENCE) -> float:
    """p-value of Kupiec's (1995) proportion-of-failures test: is the exception rate
    consistent with 1 - level? Likelihood ratio, chi-squared with one degree of freedom."""
    n, x = len(hits), sum(hits)
    p, rate = 1 - level, x / n
    stat = -2 * (_xlogy(n - x, 1 - p) + _xlogy(x, p) - _xlogy(n - x, 1 - rate) - _xlogy(x, rate))
    return erfc(sqrt(max(stat, 0.0) / 2))


def christoffersen_independence(hits: list[bool]) -> float:
    """p-value of Christoffersen's (1998) independence test: does an exception today
    change the chance of one tomorrow? First-order Markov likelihood ratio, chi-squared
    with one degree of freedom."""
    pairs = list(zip(hits, hits[1:]))
    n00 = sum(not a and not b for a, b in pairs)
    n01 = sum(not a and b for a, b in pairs)
    n10 = sum(a and not b for a, b in pairs)
    n11 = sum(a and b for a, b in pairs)
    if n01 + n11 == 0 or n00 + n10 == 0:
        return 1.0
    p0 = n01 / (n00 + n01) if n00 + n01 else 0.0
    p1 = n11 / (n10 + n11) if n10 + n11 else 0.0
    pooled = (n01 + n11) / len(pairs)
    restricted = _xlogy(n00 + n10, 1 - pooled) + _xlogy(n01 + n11, pooled)
    markov = _xlogy(n00, 1 - p0) + _xlogy(n01, p0) + _xlogy(n10, 1 - p1) + _xlogy(n11, p1)
    return erfc(sqrt(max(-2 * (restricted - markov), 0.0) / 2))


def filtered_losses(losses: list[float], decay: float = EWMA_DECAY, seed: int = 20) -> list[float]:
    """Volatility-scaled historical losses (Hull and White, 1998).

    Each past loss is divided by the EWMA volatility known before it and multiplied by the
    current EWMA volatility, so a quiet window does not understate risk once volatility has
    risen, and the reverse. The recursion is seeded with the mean square of the first `seed`
    losses and runs over the window in date order; only past losses enter.
    """
    variance = sum(loss * loss for loss in losses[:seed]) / seed
    before = []
    for loss in losses:
        before.append(sqrt(variance))
        variance = decay * variance + (1 - decay) * loss * loss
    current = sqrt(variance)
    return [loss * current / sigma if sigma > 0 else loss for loss, sigma in zip(losses, before)]


def gaussian_tail(losses: list[float], weights: tuple[float, ...]) -> tuple[float, float]:
    sigma = sqrt(sum(weight * loss**2 for weight, loss in zip(weights, losses)))
    return Z * sigma, NORMAL.pdf(Z) / (1 - CONFIDENCE) * sigma


def calendar_sessions(curves: dict[date, SpotCurve]) -> list[Session]:
    timeline = sorted(curves.items())
    shocks = [
        discount_changes(previous, current)
        for (_, previous), (_, current) in zip(timeline, timeline[1:])
    ]
    return [
        Session(as_of, realized_on, base, realized, shocks[index - LOOKBACK:index])
        for index, ((as_of, base), (realized_on, realized))
        in enumerate(zip(timeline, timeline[1:]))
        if index >= LOOKBACK and realized_on >= TEST_START
    ]


def evaluate(curves: dict[date, SpotCurve]) -> list[Observation]:
    weights = ewma_weights(LOOKBACK)
    previous_hedges = {}
    observations = []
    for session in calendar_sessions(curves):
        as_of, base = session.as_of, session.base
        realized_on, realized_curve = session.realized_on, session.realized
        realized_shock = discount_changes(base, realized_curve)
        key_shocks = tuple(
            (realized_curve.rates[tenor - 1] - base.rates[tenor - 1]) / BP
            for tenor in KEY_TENORS
        )
        reconstructed = discount_changes(base, base.shift(KEY_TENORS, key_shocks))
        _, barbell = matched_portfolios(base, STARTING_NAV)
        for name, hedge in hedge_policies(barbell, base).items():
            portfolio = Portfolio(name, (*barbell.positions, *hedge))
            pvs = discounted_cashflows(portfolio, base)
            losses = [-shock_pnl(pvs, change) for change in session.prior_shocks]
            historical_var, historical_es = historical_tail(losses, CONFIDENCE)
            ewma_var, ewma_es = gaussian_tail(losses, weights)

            turnover = hedge_turnover_value(previous_hedges.get(name, hedge), hedge, base)
            previous_hedges[name] = hedge
            realized_pnl = shock_pnl(pvs, realized_shock)
            key_rate_pnl = -fsum(
                dv01 * shock for dv01, shock in zip(key_rate_dv01(portfolio, base), key_shocks)
            )
            reconstructed_pnl = shock_pnl(pvs, reconstructed)
            observations.append(Observation(
                as_of, realized_on, name, realized_pnl, key_rate_pnl,
                reconstructed_pnl - key_rate_pnl, realized_pnl - reconstructed_pnl,
                gross_hedge_value(hedge, base) / STARTING_NAV,
                turnover / STARTING_NAV,
                historical_var, historical_es, ewma_var, ewma_es,
            ))
    if not observations:
        raise ValueError("The curve history does not cover the forecast period and lookback.")
    return observations


def quantile_loss(loss: float, forecast: float) -> float:
    error = loss - forecast
    return max(CONFIDENCE * error, (CONFIDENCE - 1) * error)


def model_stats(rows: list[Observation], model: str) -> tuple[int, int, int, float, float, float]:
    forecasts = [getattr(row, f"{model}_var_eur") for row in rows]
    losses = [-row.pnl_eur for row in rows]
    hits = [loss > var for loss, var in zip(losses, forecasts)]
    streak = longest = 0
    for hit in hits:
        streak = streak + 1 if hit else 0
        longest = max(longest, streak)
    peak_20 = max(sum(hits[max(0, index - 19):index + 1]) for index in range(len(hits)))
    score = mean(quantile_loss(loss, var) for loss, var in zip(losses, forecasts))
    avg_es = mean(getattr(row, f"{model}_es_eur") for row in rows)
    return sum(hits), longest, peak_20, score, median(forecasts), avg_es


def write_backtest(rows: list[Observation], output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    with (output / "daily_backtest.csv").open("w", encoding="utf-8", newline="") as target:
        writer = csv.writer(target, lineterminator="\n")
        columns = tuple(field.name for field in fields(Observation))
        writer.writerow(columns)
        for row in rows:
            writer.writerow(
                f"{value:.2f}" if column.endswith("_eur")
                else f"{value:.8f}" if column.endswith("_ratio")
                else value
                for column, value in zip(columns, astuple(row))
            )

    strategies = tuple(dict.fromkeys(row.strategy for row in rows))
    lines = [
        "# Walk-forward hedge review", "",
        f"Realized sessions {rows[0].realized_on} through {rows[-1].realized_on}. "
        f"Source: ECB statistics. NAV is {euro(STARTING_NAV)} per strategy.", "",
        "## Hedge effectiveness", "",
        "| Window | Hedge | Sessions | Daily P&L vol | Worst day | Worst date | Median gross hedge / NAV | Median hedge turnover / NAV |",
        "|---|---|---:|---:|---:|---|---:|---:|",
    ]
    for window, (start, end) in WINDOWS.items():
        for strategy in strategies:
            cohort = [row for row in rows if start <= row.realized_on <= end and row.strategy == strategy]
            if len(cohort) < 2:
                continue
            worst = min(cohort, key=lambda row: row.pnl_eur)
            vol = stdev(row.pnl_eur for row in cohort)
            gross = median(row.gross_hedge_nav_ratio for row in cohort)
            turnover = median(row.hedge_turnover_nav_ratio for row in cohort)
            lines.append(
                f"| {window} | {strategy} | {len(cohort)} | {euro(vol)} | "
                f"{euro(worst.pnl_eur)} | {worst.realized_on} | {gross:.2%} | {turnover:.2%} |"
            )

    lines.extend([
        "", "## What drove each strategy's worst day", "",
        "| Hedge | Date | Actual P&L | Linear key-rate P&L | Nonlinear P&L | Within-bucket P&L |",
        "|---|---|---:|---:|---:|---:|",
    ])
    for strategy in strategies:
        worst = min((row for row in rows if row.strategy == strategy), key=lambda row: row.pnl_eur)
        lines.append(
            f"| {strategy} | {worst.realized_on} | {euro(worst.pnl_eur)} | "
            f"{euro(worst.linear_key_rate_eur)} | {euro(worst.nonlinear_pnl_eur)} | "
            f"{euro(worst.within_bucket_pnl_eur)} |"
        )
    lines.extend([
        "", "Within-bucket P&L is the difference between full revaluation using all ten "
        "observed maturities and full revaluation using shocks interpolated from 2Y, 5Y and 10Y. "
        "The nonlinear term compares the interpolated revaluation with its linear estimate.",
        "", "## VaR challenger", "",
        f"Both models forecast one-session {CONFIDENCE:.1%} VaR and expected shortfall using "
        f"the previous {LOOKBACK} observed curve changes applied to current exposures.", "",
        "| Window | Hedge | Model | Breaches / expected | Longest streak | Peak breaches in 20 sessions | Mean quantile loss | Median VaR | Mean ES |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|",
    ])
    for window, (start, end) in WINDOWS.items():
        for strategy in strategies:
            cohort = [row for row in rows if start <= row.realized_on <= end and row.strategy == strategy]
            if not cohort:
                continue
            for model in ("historical", "ewma"):
                hits, streak, peak, score, var, es = model_stats(cohort, model)
                lines.append(
                    f"| {window} | {strategy} | {model.upper() if model == 'ewma' else model.title()} | "
                    f"{hits} / {len(cohort) * (1 - CONFIDENCE):.1f} | {streak} | {peak} | "
                    f"{euro(score)} | {euro(var)} | {euro(es)} |"
                )
    lines.extend([
        "", "Quantile loss compares forecast accuracy within a hedge strategy. Lower is better. "
        "The expected breach count is a calibration reference. Streak and rolling counts describe "
        "timing within the selected window.", "",
        "Gross hedge and turnover are marked hedge-leg values relative to starting NAV. "
        "Turnover excludes the underlying barbell and the initial setup. Cash earns zero over the session. "
        "The study resets to constant maturity and excludes carry, roll-down, financing and transaction costs.", "",
    ])
    (output / "hedge_backtest.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("build"), help="Report directory")
    args = parser.parse_args()
    rows = evaluate(load_curves(HISTORY))
    write_backtest(rows, args.output)
    print(f"Wrote {args.output / 'hedge_backtest.md'} and {args.output / 'daily_backtest.csv'}.")


if __name__ == "__main__":
    main()
