"""Validate hedge repairs on every next-session mark, including a later period."""

import csv
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from statistics import mean

import numpy as np

from .backtest import CONFIDENCE, Session, historical_tail
from .experiment import STARTING_NAV, euro
from .hedges import GROSS_CAP, gross_hedge_value, hedge_policies
from .planning import HEDGE_SETS, MENU_LABELS, optimize_hedge
from .risk import Portfolio, matched_portfolios

LATER_PERIOD = date(2026, 1, 1)
POLICIES = {"blend": "Capped blend", **{key: f"ES · {label}" for key, label in MENU_LABELS.items()}}
BLOCK_SIZE = 20
BOOTSTRAP_TRIALS = 2_000


@dataclass(frozen=True)
class ReplayMark:
    as_of: date
    realized_on: date
    policy: str
    pnl: float
    gross_ratio: float


def replay(sessions: list[Session]) -> list[ReplayMark]:
    marks = []
    for session in sessions:
        _, barbell = matched_portfolios(session.base, STARTING_NAV)
        candidates = {"blend": hedge_policies(barbell, session.base)["125% gross cap"]}
        for key, (instruments, leg_caps) in HEDGE_SETS.items():
            candidates[key] = optimize_hedge(
                barbell, session.base, session.prior_shocks, instruments, GROSS_CAP, leg_caps
            ).legs

        for key, hedge in candidates.items():
            portfolio = Portfolio(POLICIES[key], (*barbell.positions, *hedge))
            pnl = portfolio.pv_change(session.base, session.realized)
            gross = gross_hedge_value(hedge, session.base) / STARTING_NAV
            marks.append(ReplayMark(session.as_of, session.realized_on, key, pnl, gross))
    return marks


def tail_average(losses: np.ndarray) -> np.ndarray:
    """Calculate empirical 97.5% ES along the last axis."""
    count = losses.shape[-1] * (1 - CONFIDENCE)
    whole = int(count)
    ordered_tail = np.partition(losses, losses.shape[-1] - whole - 1, axis=-1)[..., -whole - 1:]
    boundary = ordered_tail[..., 0] * (count - whole)
    return (np.sum(ordered_tail[..., 1:], axis=-1) + boundary) / count


def paired_es_interval(baseline: list[float], candidate: list[float]) -> tuple[float, float]:
    """Percentile interval for candidate minus baseline ES, resampling aligned dates."""
    if len(baseline) != len(candidate) or len(baseline) < BLOCK_SIZE:
        raise ValueError("The paired block bootstrap needs equally long series of at least 20 sessions.")
    rng = np.random.default_rng(20260914)
    size = len(baseline)
    blocks = (size + BLOCK_SIZE - 1) // BLOCK_SIZE
    starts = rng.integers(0, size - BLOCK_SIZE + 1, size=(BOOTSTRAP_TRIALS, blocks, 1))
    indices = (starts + np.arange(BLOCK_SIZE)).reshape(BOOTSTRAP_TRIALS, -1)[:, :size]
    differences = tail_average(np.array(candidate)[indices]) - tail_average(np.array(baseline)[indices])
    lower, upper = np.quantile(differences, (0.025, 0.975))
    return float(lower), float(upper)


def summarize(marks: list[ReplayMark]) -> list[dict]:
    if not marks:
        raise ValueError("No validation marks.")
    periods = (
        ("Historical evaluation", [row for row in marks if row.realized_on < LATER_PERIOD]),
        ("2026 follow-up", [row for row in marks if row.realized_on >= LATER_PERIOD]),
    )
    panels = []
    for label, rows in periods:
        if not rows:
            continue
        baseline = [-row.pnl for row in rows if row.policy == "blend"]
        policies = []
        for key, name in POLICIES.items():
            cohort = [row for row in rows if row.policy == key]
            losses = [-row.pnl for row in cohort]
            _, es = historical_tail(losses, CONFIDENCE)
            policies.append({
                "key": key, "strategy": name, "sessions": len(cohort),
                "worst_loss": max(losses), "tail_loss": es,
                "average_gross": mean(row.gross_ratio for row in cohort),
                "delta_interval": None if key == "blend" else paired_es_interval(baseline, losses),
            })
        panels.append({
            "label": label, "first": str(rows[0].realized_on), "last": str(rows[-1].realized_on),
            "rows": policies,
        })
    return panels


def write_replay(marks: list[ReplayMark], panels: list[dict], output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    with (output / "hedge_validation.csv").open("w", encoding="utf-8", newline="") as target:
        writer = csv.writer(target, lineterminator="\n")
        writer.writerow(("as_of", "realized_on", "policy", "pnl_eur", "gross_nav_ratio"))
        for mark in marks:
            writer.writerow((mark.as_of, mark.realized_on, mark.policy,
                             f"{mark.pnl:.2f}", f"{mark.gross_ratio:.8f}"))

    lines = [
        "# Daily hedge repair validation", "",
        "All policies use a 125% gross cap and target zero parallel DV01. Each hedge is fitted "
        "on the prior 250 changes and marked on the next observed ECB curve.", "",
    ]
    for panel in panels:
        lines.extend([
            f'## {panel["label"]}', "",
            f'{panel["first"]} through {panel["last"]}.', "",
            "| Policy | Sessions | Realized 97.5% ES | Worst loss | Mean gross / NAV | ES change vs blend, 95% interval |",
            "|---|---:|---:|---:|---:|---:|",
        ])
        for row in panel["rows"]:
            interval = "—"
            if row["delta_interval"] is not None:
                lower, upper = row["delta_interval"]
                interval = f"[{euro(lower)}, {euro(upper)}]"
            lines.append(
                f'| {row["strategy"]} | {row["sessions"]:,} | {euro(row["tail_loss"])} | '
                f'{euro(row["worst_loss"])} | {row["average_gross"]:.2%} | {interval} |'
            )
        lines.append("")
    lines.extend([
        "Intervals resample paired 20-session blocks within each period, with 2,000 draws. "
        "Negative changes indicate lower ES. The later period has about six observations "
        "in its empirical tail and the interval is descriptive.", "",
        "Source: ECB statistics. Positions, hedge availability and limits are illustrative. "
        "Returns exclude carry, financing, execution costs and roll-down.", "",
    ])
    (output / "hedge_validation.md").write_text("\n".join(lines), encoding="utf-8")
