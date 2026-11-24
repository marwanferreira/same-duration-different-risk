"""Validate benchmark-only risk against a two-curve sovereign basis model."""

import csv
from dataclasses import dataclass
from datetime import date
from itertools import accumulate
from math import expm1, fsum
from pathlib import Path
from statistics import mean

from .backtest import (
    CONFIDENCE,
    LOOKBACK,
    TEST_START,
    discount_changes,
    discounted_cashflows,
    historical_tail,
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


def forecasts(flows: Flows, history: list[FactorMove]) -> tuple[float, float]:
    benchmark = tuple(a + b for a, b in zip(flows.broad, flows.hedge))
    rates_only = [-shock_pnl(benchmark, move.benchmark) for move in history]
    joint = [
        -shock_pnl(flows.broad, move.broad) - shock_pnl(flows.hedge, move.benchmark)
        for move in history
    ]
    return historical_tail(rates_only, CONFIDENCE)[0], historical_tail(joint, CONFIDENCE)[0]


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
        rate_var, joint_var = forecasts(flows, changes[index - LOOKBACK:index])
        marks.append(BasisMark(
            as_of, realized_on, shock_pnl(flows.broad, move.broad),
            attribute(flows, move), rate_var, joint_var,
        ))
    return marks


def validation_rows(marks: list[BasisMark]) -> list[dict]:
    panels = []
    periods = (
        ("2020–2025", [row for row in marks if row.realized_on < LATER_PERIOD]),
        ("2026 follow-up", [row for row in marks if row.realized_on >= LATER_PERIOD]),
    )
    for label, rows in periods:
        if not rows:
            continue
        for name, field in (("Benchmark only", "rate_only_var"), ("Benchmark + basis", "joint_var")):
            losses = [-row.attribution.total for row in rows]
            estimates = [getattr(row, field) for row in rows]
            panels.append({
                "period": label,
                "model": name,
                "sessions": len(rows),
                "expected": (1 - CONFIDENCE) * len(rows),
                "exceptions": sum(loss > var for loss, var in zip(losses, estimates)),
                "score": mean(quantile_loss(loss, var) for loss, var in zip(losses, estimates)),
            })
    return panels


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
            "basis_pnl_eur", "benchmark_only_var_eur", "joint_var_eur",
        ))
        for mark in marks:
            values = (mark.broad_unhedged, mark.attribution.total, mark.attribution.benchmark,
                      mark.attribution.basis, mark.rate_only_var, mark.joint_var)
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
        "| Period | Model | Sessions | Exceptions | Expected exceptions | Mean quantile loss |",
        "|---|---|---:|---:|---:|---:|",
    ])
    for row in validation:
        lines.append(
            f'| {row["period"]} | {row["model"]} | {row["sessions"]:,} | {row["exceptions"]:,} | '
            f'{row["expected"]:.1f} | {euro(row["score"])} |'
        )
    lines.extend([
        "", "## 2026 exception concentration", "",
        f"The earliest {window.sessions}-session window with the maximum joint VaR exception count "
        f"ran from {window.first} to {window.last}, with **{window.exceptions} exceptions**.",
        "The interval was selected after scoring all full windows. The count describes where misses "
        "concentrated and carries no standalone significance claim.", "",
        "The benchmark-only model holds the basis fixed. The joint model reuses date-matched benchmark "
        "and basis moves from the prior 250 observations. Both forecast the same next-session hedged P&L. "
        "The aggregate basis can reflect issuer mix, liquidity and credit effects. "
        "Holdings and hedges are hypothetical and exclude execution and financing costs.", "",
    ])
    (output / "sovereign_basis.md").write_text("\n".join(lines), encoding="utf-8")


def load_basis(aaa: dict[date, SpotCurve]) -> dict[date, CurvePair]:
    return align_curves(aaa, load_curves(BROAD_CURVES))
