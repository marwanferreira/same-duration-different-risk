"""Validate benchmark-only risk against a two-curve sovereign basis model."""

import csv
from dataclasses import dataclass
from datetime import date
from itertools import accumulate
from math import expm1, fsum
from pathlib import Path
from statistics import mean, pstdev

from .backtest import (
    CONFIDENCE,
    LOOKBACK,
    TEST_START,
    discount_changes,
    discounted_cashflows,
    christoffersen_independence,
    filtered_losses,
    historical_tail,
    kupiec_pof,
    quantile_loss,
    shock_pnl,
)
from .experiment import STARTING_NAV, euro
from .hedges import DIRECT_BOND, LADDER, key_rate_hedge
from .market_data import DATA, TENORS, load_curves
from .risk import BP, Portfolio, SpotCurve, key_rate_dv01, matched_portfolios

BROAD_CURVES = DATA / "ecb_all_ratings.csv.gz"
AAA_HEDGES = (*LADDER[:2], DIRECT_BOND)
LATER_PERIOD = date(2026, 1, 1)

DECAYS = (0.90, 0.94, 0.97, 0.99)  # sensitivity of the volatility-scaled model; 0.94 is the reported one
STRESS_STEP = 21  # candidate stress windows start every 21 sessions (about one month)

@dataclass(frozen=True)
class CurvePair:
    aaa: SpotCurve
    broad: SpotCurve

    def basis_bp(self) -> tuple[float, ...]:
        return tuple((broad - aaa) / BP for aaa, broad in zip(self.aaa.rates, self.broad.rates))


@dataclass(frozen=True)
class FactorMove:
    benchmark: tuple[float, ...]
    basis: tuple[float, ...]
    broad: tuple[float, ...]


@dataclass(frozen=True)
class Flows:
    broad: tuple[float, ...]
    hedge: tuple[float, ...]


@dataclass(frozen=True)
class Attribution:
    benchmark: float
    basis: float
    total: float


@dataclass(frozen=True)
class BasisMark:
    as_of: date
    realized_on: date
    broad_unhedged: float
    attribution: Attribution
    rate_only_var: float
    joint_var: float
    filtered_var: float = float("nan")  # joint scenarios, volatility-scaled
    full_history_var: float = float("nan")  # joint scenarios, every prior session since 2017
    stressed_var: float = float("nan")  # joint scenarios, worst prior 250-session window
    filtered_full_var: float = float("nan")  # every prior session, volatility-scaled
    decay_vars: tuple[float, ...] = ()  # 250-session volatility-scaled VaR for each of DECAYS
    history_rank: int = 0  # prior sessions whose joint scenario loss was at least the realized loss
    history_size: int = 0


@dataclass(frozen=True)
class ExceptionWindow:
    first: date
    last: date
    sessions: int
    exceptions: int


def peak_joint_exceptions(marks: list[BasisMark], sessions: int = 20) -> ExceptionWindow:
    """Return the first full window with the most joint-VaR exceptions."""
    if not 0 < sessions <= len(marks):
        raise ValueError("The exception window needs a positive, complete sample.")
    totals = list(accumulate(
        (-mark.attribution.total > mark.joint_var for mark in marks), initial=0
    ))
    end = max(range(sessions, len(totals)), key=lambda stop: totals[stop] - totals[stop - sessions])
    start = end - sessions
    return ExceptionWindow(
        marks[start].realized_on, marks[end - 1].realized_on, sessions, totals[end] - totals[start],
    )


def align_curves(
    aaa: dict[date, SpotCurve], broad: dict[date, SpotCurve]
) -> dict[date, CurvePair]:
    """Use exactly the AAA trading calendar, failing if a broad mark is missing."""
    missing = aaa.keys() - broad.keys()
    if missing:
        raise ValueError(f"Missing all-ratings curve on {min(missing)} ({len(missing)} missing sessions).")
    return {day: CurvePair(aaa[day], broad[day]) for day in sorted(aaa)}


def factor_move(start: CurvePair, end: CurvePair) -> FactorMove:
    spread_shock = (after - before for before, after in zip(start.basis_bp(), end.basis_bp()))
    return FactorMove(
        discount_changes(start.aaa, end.aaa),
        tuple(expm1(-year * BP * spread) for year, spread in zip(TENORS, spread_shock)),
        discount_changes(start.broad, end.broad),
    )


def portfolios(pair: CurvePair) -> tuple[Portfolio, Portfolio]:
    _, barbell = matched_portfolios(pair.broad, STARTING_NAV)
    holdings = key_rate_hedge(
        barbell, pair.broad, hedge_curve=pair.aaa, instruments=AAA_HEDGES
    )
    return barbell, Portfolio("AAA sovereign hedge", holdings)


def cashflows(pair: CurvePair, book: Portfolio, hedge: Portfolio) -> Flows:
    return Flows(discounted_cashflows(book, pair.broad), discounted_cashflows(hedge, pair.aaa))


def attribute(flows: Flows, move: FactorMove) -> Attribution:
    """Split the nonlinear interaction equally between benchmark and basis."""
    benchmark_only = shock_pnl(flows.broad, move.benchmark) + shock_pnl(flows.hedge, move.benchmark)
    basis_only = shock_pnl(flows.broad, move.basis)
    total = shock_pnl(flows.broad, move.broad) + shock_pnl(flows.hedge, move.benchmark)
    benchmark = (benchmark_only + total - basis_only) / 2
    return Attribution(benchmark, total - benchmark, total)


def _joint_loss(flows: Flows, move: FactorMove) -> float:
    return -shock_pnl(flows.broad, move.broad) - shock_pnl(flows.hedge, move.benchmark)


def forecasts(flows: Flows, history: list[FactorMove]) -> tuple[float, float, float]:
    benchmark = tuple(a + b for a, b in zip(flows.broad, flows.hedge))
    rates_only = [-shock_pnl(benchmark, move.benchmark) for move in history]
    joint = [_joint_loss(flows, move) for move in history]
    return (
        historical_tail(rates_only, CONFIDENCE)[0],
        historical_tail(joint, CONFIDENCE)[0],
        historical_tail(filtered_losses(joint), CONFIDENCE)[0],
    )


def evaluate_basis(pairs: dict[date, CurvePair]) -> list[BasisMark]:
    timeline = sorted(pairs.items())
    changes = [factor_move(before, after) for (_, before), (_, after) in zip(timeline, timeline[1:])]
    marks = []
    for index in range(LOOKBACK, len(changes)):
        as_of, pair = timeline[index]
        realized_on = timeline[index + 1][0]
        if realized_on < TEST_START:
            continue
        flows = cashflows(pair, *portfolios(pair))
        move = changes[index]
        rate_var, joint_var, filtered_var = forecasts(flows, changes[index - LOOKBACK:index])
        prior = [_joint_loss(flows, past) for past in changes[:index]]
        realized = attribute(flows, move)
        marks.append(BasisMark(
            as_of, realized_on, shock_pnl(flows.broad, move.broad),
            realized, rate_var, joint_var, filtered_var,
            historical_tail(prior, CONFIDENCE)[0],
            max(
                historical_tail(prior[start:start + LOOKBACK], CONFIDENCE)[0]
                for start in range(0, len(prior) - LOOKBACK + 1, STRESS_STEP)
            ),
            historical_tail(filtered_losses(prior), CONFIDENCE)[0],
            tuple(historical_tail(filtered_losses(prior[-LOOKBACK:], d), CONFIDENCE)[0] for d in DECAYS),
            sum(loss >= -realized.total for loss in prior), len(prior),
        ))
    return marks


VALIDATED_MODELS = (
    ("Benchmark only", "rate_only_var"),
    ("Benchmark + basis", "joint_var"),
    ("Benchmark + basis, volatility-scaled", "filtered_var"),
)
LOOKBACK_MODELS = (
    ("Previous 250 sessions", "joint_var"),
    ("Previous 250, volatility-scaled", "filtered_var"),
    ("Every prior session since 2017", "full_history_var"),
    ("Worst prior 250-session window", "stressed_var"),
    ("Every prior session, volatility-scaled", "filtered_full_var"),
)


def _periods(marks: list[BasisMark]) -> tuple[tuple[str, list[BasisMark]], ...]:
    return (
        ("2020–2025", [row for row in marks if row.realized_on < LATER_PERIOD]),
        ("2026 follow-up", [row for row in marks if row.realized_on >= LATER_PERIOD]),
    )


def _score(label: str, name: str, rows: list[BasisMark], field) -> dict:
    losses = [-row.attribution.total for row in rows]
    estimates = [field(row) if callable(field) else getattr(row, field) for row in rows]
    hits = [loss > var for loss, var in zip(losses, estimates)]
    return {
        "period": label,
        "model": name,
        "sessions": len(rows),
        "expected": (1 - CONFIDENCE) * len(rows),
        "exceptions": sum(hits),
        "back_to_back": sum(a and b for a, b in zip(hits, hits[1:])),
        "peak_20": max(sum(hits[start:start + 20]) for start in range(max(1, len(hits) - 19))),
        "mean_var": mean(estimates),
        "coverage_p": kupiec_pof(hits),
        "independence_p": christoffersen_independence(hits),
        "score": mean(quantile_loss(loss, var) for loss, var in zip(losses, estimates)),
    }


def validation_rows(marks: list[BasisMark], models=VALIDATED_MODELS) -> list[dict]:
    return [
        _score(label, name, rows, field)
        for label, rows in _periods(marks) if rows
        for name, field in models
    ]


def case_payload(mark: BasisMark, pairs: dict[date, CurvePair]) -> dict:
    base, realized = pairs[mark.as_of], pairs[mark.realized_on]
    book, hedge = portfolios(base)
    flows = cashflows(base, book, hedge)
    book_dv01 = key_rate_dv01(book, base.broad)
    hedge_dv01 = key_rate_dv01(hedge, base.aaa)
    return {
        "as_of": str(mark.as_of),
        "realized_on": str(mark.realized_on),
        "benchmark_pnl": mark.attribution.benchmark,
        "basis_pnl": mark.attribution.basis,
        "pnl": mark.attribution.total,
        "unhedged": mark.broad_unhedged,
        "rate_var": mark.rate_only_var,
        "joint_var": mark.joint_var,
        "benchmark_dv01": fsum((*book_dv01, *hedge_dv01)),
        "basis_dv01": fsum(book_dv01),
        "benchmark_shift": [(after - before) / BP for before, after in zip(base.aaa.rates, realized.aaa.rates)],
        "basis_shift": [after - before for before, after in zip(base.basis_bp(), realized.basis_bp())],
        "book_pvs": flows.broad,
        "hedge_pvs": flows.hedge,
    }


def write_audit(
    marks: list[BasisMark], validation: list[dict], cases: list[dict],
    window: ExceptionWindow, output: Path,
) -> None:
    output.mkdir(parents=True, exist_ok=True)
    with (output / "sovereign_basis.csv").open("w", newline="", encoding="utf-8") as target:
        writer = csv.writer(target, lineterminator="\n")
        writer.writerow((
            "as_of", "realized_on", "unhedged_pnl_eur", "hedged_pnl_eur", "benchmark_pnl_eur",
            "basis_pnl_eur", "benchmark_only_var_eur", "joint_var_eur", "joint_filtered_var_eur",
            "joint_full_history_var_eur", "joint_stressed_var_eur",
        ))
        for mark in marks:
            values = (mark.broad_unhedged, mark.attribution.total, mark.attribution.benchmark,
                      mark.attribution.basis, mark.rate_only_var, mark.joint_var, mark.filtered_var,
                      mark.full_history_var, mark.stressed_var)
            writer.writerow((mark.as_of, mark.realized_on, *(f"{value:.2f}" for value in values)))

    lines = [
        "# Sovereign basis risk", "",
        "Source: ECB statistics. €100m simulated barbell discounted on the all-ratings curve, "
        "hedged at three nodes on the AAA curve. The basis is the all-ratings curve minus the AAA curve.", "",
        "## Selected investigations", "",
        "| Realized date | Unhedged P&L | Hedged P&L | Benchmark contribution | Basis contribution | Benchmark-only VaR | Joint VaR |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for case in cases:
        values = (case[key] for key in ("unhedged", "pnl", "benchmark_pnl", "basis_pnl", "rate_var", "joint_var"))
        lines.append(f'| {case["realized_on"]} | ' + " | ".join(euro(value) for value in values) + " |")
    lines.extend([
        "", "## Next-session forecast validation", "",
        "| Period | Model | Sessions | Exceptions | Expected exceptions | Back-to-back | Peak in 20 sessions | Coverage p | Independence p | Mean VaR | Mean quantile loss |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for row in validation:
        lines.append(
            f'| {row["period"]} | {row["model"]} | {row["sessions"]:,} | {row["exceptions"]:,} | '
            f'{row["expected"]:.1f} | {row["back_to_back"]} | {row["peak_20"]} | {_p(row["coverage_p"])} | {_p(row["independence_p"])} | {euro(row["mean_var"])} | '
            f'{euro(row["score"])} |'
        )
    lines.extend([
        "",
        "The volatility-scaled model uses the same joint scenarios, rescaled by the ratio of today's EWMA "
        "volatility of the scenario P&L (decay 0.94, the value used for the Gaussian model, fixed in advance) "
        "to the volatility known before each scenario (Hull and White, 1998). Back-to-back counts exceptions "
        "on consecutive sessions; the peak is the most exceptions in any 20-session window of the period. "
        "Coverage p is Kupiec's proportion-of-failures test of the exception rate against 2.5%; independence p is "
        "Christoffersen's test that an exception does not change the chance of one on the next session. Small "
        "values reject the model. The 2026 sample is short, so both tests have little power there.",
    ])
    lines.extend([
        "", "## 2026 exception concentration", "",
        f"The earliest {window.sessions}-session window with the maximum joint VaR exception count "
        f"ran from {window.first} to {window.last}, with **{window.exceptions} exceptions**.",
        "The interval was selected after scoring all full windows. The count describes where misses "
        "concentrated and carries no standalone significance claim.", "",
        f"The volatility-scaled joint model records **{_filtered_in(marks, window)} exceptions** in the same "
        "window: scaling by recent volatility does not remove this cluster. It began after a quiet spell, when "
        "the scaled VaR sat below the unscaled one, and the scaled model then rose faster once losses arrived.", "",
        *_cluster_section(marks, window),
        "The benchmark-only model holds the basis fixed. The joint model reuses date-matched benchmark "
        "and basis moves from the prior 250 observations. Both forecast the same next-session hedged P&L. "
        "The aggregate basis can reflect issuer mix, liquidity and credit effects. "
        "Holdings and hedges are hypothetical and exclude execution and financing costs.", "",
    ])
    (output / "sovereign_basis.md").write_text("\n".join(lines), encoding="utf-8")


def _cluster_section(marks: list[BasisMark], window: ExceptionWindow) -> list[str]:
    inside = [m for m in marks if window.first <= m.realized_on <= window.last]
    misses = [m for m in inside if -m.attribution.total > m.joint_var]
    lines = [
        "## What the 2026 cluster was", "",
        "| Realized date | Hedged P&L | Basis contribution | Joint VaR | Sessions since 2017 with a scenario loss at least as large |",
        "|---|---:|---:|---:|---:|",
    ]
    for m in misses:
        lines.append(
            f"| {m.realized_on} | {euro(m.attribution.total)} | {euro(m.attribution.basis)} | "
            f"{euro(m.joint_var)} | {m.history_rank:,} of {m.history_size:,} |"
        )
    start = marks.index(inside[0])
    before = pstdev(m.attribution.basis for m in marks[max(0, start - LOOKBACK):start])
    during = pstdev(m.attribution.basis for m in inside)
    basis_share = fsum(m.attribution.basis for m in misses) / fsum(m.attribution.total for m in misses)
    lines.extend([
        "",
        f"The basis accounts for {basis_share:.0%} of the loss on these sessions: the all-ratings curve "
        "widened against AAA while the AAA hedge held the benchmark. None of the losses was new to the "
        "history. Applied to the current book, between "
        f"{min(m.history_rank for m in misses)} and {max(m.history_rank for m in misses)} earlier sessions "
        "produced a loss at least as large. The 250-session window contained too few of them: the standard "
        f"deviation of daily basis P&L was {euro(before)} over the 250 sessions before the cluster and "
        f"{euro(during)} inside it.", "",
        "## How much history the joint model should see", "",
        "The same joint scenarios with different windows, all fixed in advance and using only prior sessions. "
        f"The stressed window is the 250-session window with the highest VaR for the current book, searched "
        f"every {STRESS_STEP} sessions back to 2017.", "",
        "| Period | Window | Exceptions | Expected | Coverage p | Independence p | Mean VaR | Mean quantile loss |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ])
    for row in validation_rows(marks, LOOKBACK_MODELS):
        lines.append(
            f'| {row["period"]} | {row["model"]} | {row["exceptions"]} | {row["expected"]:.1f} | '
            f'{_p(row["coverage_p"])} | {_p(row["independence_p"])} | {euro(row["mean_var"])} | {euro(row["score"])} |'
        )
    lines.extend([
        "",
        "No single window passes everywhere. The full history would have caught 2026 at the right rate, but "
        "in 2020–2025 it had too few exceptions and its misses still came in runs, because it is slow to "
        "react; early in 2020 it also had only three years to draw on. The stressed window is a capital "
        "measure rather than a forecast: it almost never misses and costs two to three times the rolling VaR. "
        "Scaling the full history by volatility (filtered historical simulation in its usual form) is the best "
        "model in 2020–2025, yet in 2026 it misses as often as the 250-session window: rescaling every past "
        "move to today's calm volatility removes exactly the large old moves that made the unscaled history "
        "work. At a one-session horizon, nothing in recent volatility announced the September cluster.", "",
        "## Is decay 0.94 a lucky choice?", "",
        "The 250-session volatility-scaled model with other decays. The reported model was fixed at 0.94 "
        "before scoring; this table checks the conclusion does not hinge on it.", "",
        "| Period | Decay | Exceptions | Expected | Coverage p | Independence p | Mean VaR |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ])
    for label, rows in _periods(marks):
        for index, decay in enumerate(DECAYS):
            row = _score(label, f"{decay:.2f}", rows, lambda mark, i=index: mark.decay_vars[i])
            lines.append(
                f'| {label} | {row["model"]} | {row["exceptions"]} | {row["expected"]:.1f} | '
                f'{_p(row["coverage_p"])} | {_p(row["independence_p"])} | {euro(row["mean_var"])} |'
            )
    lines.extend([
        "",
        "Faster decays (0.90 and 0.94) remove the runs of misses in 2020–2025. Slower ones behave more like "
        "the unscaled window: the independence p-value falls to 0.11 at 0.97 and below 0.001 at 0.99. None "
        "of the decays clears the 2026 cluster.", "",
    ])
    return lines


def _p(value: float) -> str:
    return "<0.001" if value < 0.001 else f"{value:.3f}"


def _filtered_in(marks: list[BasisMark], window: ExceptionWindow) -> int:
    return sum(
        -mark.attribution.total > mark.filtered_var
        for mark in marks if window.first <= mark.realized_on <= window.last
    )


def load_basis(aaa: dict[date, SpotCurve]) -> dict[date, CurvePair]:
    return align_curves(aaa, load_curves(BROAD_CURVES))
