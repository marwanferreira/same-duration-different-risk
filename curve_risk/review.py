"""Build an offline risk review and a calendar-sampled test of hedge repairs."""

import argparse
import csv
import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .backtest import (
    CONFIDENCE, HISTORY, LOOKBACK, TEST_START, discount_changes, discounted_cashflows,
    historical_tail, shock_pnl,
)
from .experiment import STARTING_NAV, euro
from .hedges import GROSS_CAP, LADDER, gross_hedge_value, hedge_policies
from .market_data import DATA, TENORS, load_curves
from .planning import optimize_hedge
from .risk import BP, KEY_TENORS, Bond, Portfolio, SpotCurve, matched_portfolios

CAPS = (1.10, GROSS_CAP, 1.50, 2.00)
DIRECT_BOND = Bond(10, 0.035)
HEDGE_SETS = {
    "proxy": (LADDER, {}),
    "limited": ((*LADDER, DIRECT_BOND), {DIRECT_BOND: 0.20}),
    "direct": ((*LADDER, DIRECT_BOND), {}),
}
MENU_LABELS = {
    "proxy": "8Y proxy only",
    "limited": "10Y capped at 20% of NAV",
    "direct": "10Y available",
}
RECENT_CURVES = DATA / "ecb_aaa_2026.csv.gz"
CASES = {
    date(2026, 9, 14): "A recent VaR exception",
    date(2022, 8, 30): "When the key-rate hedge missed",
    date(2022, 11, 11): "When the 125% cap mattered",
    date(2020, 3, 20): "When the curve shifted unevenly",
}
LOSS_LIMIT = 50_000
TEMPLATE = Path(__file__).with_name("review_template.html")


@dataclass(frozen=True)
class Session:
    as_of: date
    realized_on: date
    base: SpotCurve
    realized: SpotCurve
    prior_shocks: list[tuple[float, ...]]


def calendar_sessions(curves: dict[date, SpotCurve]) -> list[Session]:
    timeline = sorted(curves.items())
    changes = [discount_changes(base, after) for (_, base), (_, after) in zip(timeline, timeline[1:])]
    sessions = []
    for index in range(LOOKBACK, len(timeline) - 1):
        as_of, base = timeline[index]
        realized_on, realized = timeline[index + 1]
        if realized_on >= TEST_START:
            sessions.append(Session(as_of, realized_on, base, realized, changes[index - LOOKBACK:index]))
    return sessions


def month_openings(sessions: list[Session]) -> list[Session]:
    """Select the first realized session of each month, by calendar alone."""
    selected = {}
    for session in sessions:
        day = session.realized_on
        selected.setdefault((day.year, day.month), session)
    return list(selected.values())


def review_curves(session: Session) -> tuple[list[float], list[float]]:
    base, realized = session.base, session.realized
    observed = [(right - left) / BP for left, right in zip(base.rates, realized.rates)]
    reconstructed = base.shift(KEY_TENORS, tuple(observed[year - 1] for year in KEY_TENORS))
    fitted = [(right - left) / BP for left, right in zip(base.rates, reconstructed.rates)]
    return observed, fitted


def case_review(session: Session, snapshot_date: date) -> dict:
    result = {
        "title": CASES[session.realized_on],
        "as_of": session.as_of.isoformat(),
        "realized_on": session.realized_on.isoformat(),
        "snapshot_date": snapshot_date.isoformat(),
        "loss_limit": LOSS_LIMIT,
    }
    if snapshot_date != session.as_of:
        return result | {"status": "withheld"}

    _, barbell = matched_portfolios(session.base, STARTING_NAV)
    policies = hedge_policies(barbell, session.base)
    incumbent_name = "125% gross cap" if session.realized_on == date(2022, 11, 11) else "Key-rate hedge"
    incumbent_legs = policies[incumbent_name]
    incumbent = Portfolio(incumbent_name, (*barbell.positions, *incumbent_legs))
    pvs = discounted_cashflows(incumbent, session.base)
    observed, fitted = review_curves(session)
    reconstructed = session.base.shift(TENORS, tuple(fitted))
    replay = discount_changes(session.base, session.realized)
    incumbent_pnl = shock_pnl(pvs, replay)
    fitted_pnl = shock_pnl(pvs, discount_changes(session.base, reconstructed))
    incumbent_var, incumbent_es = historical_tail(
        [-shock_pnl(pvs, move) for move in session.prior_shocks], CONFIDENCE
    )

    alternatives = {}
    current_values = {leg.bond: leg.value(session.base) for leg in incumbent_legs}
    for menu, (instruments, leg_caps) in HEDGE_SETS.items():
        options = []
        for cap in CAPS:
            plan = optimize_hedge(barbell, session.base, session.prior_shocks, instruments, cap, leg_caps)
            repaired = Portfolio("Tail-risk hedge", (*barbell.positions, *plan.legs))
            values = {leg.bond: leg.value(session.base) for leg in plan.legs}
            bonds = sorted(values.keys() | current_values.keys(), key=lambda bond: bond.maturity)
            options.append({
                "cap": cap,
                "gross": gross_hedge_value(plan.legs, session.base) / STARTING_NAV,
                "es": plan.expected_shortfall,
                "next_pnl": repaired.pv_change(session.base, session.realized),
                "trades": [
                    {"tenor": bond.maturity, "change": values.get(bond, 0) - current_values.get(bond, 0)}
                    for bond in bonds
                ],
            })
        alternatives[menu] = options

    status = "within_limit"
    if -incumbent_pnl > LOSS_LIMIT:
        status = "breach"
    elif -incumbent_pnl > incumbent_var:
        status = "var_exception"
    return result | {
        "status": status,
        "incumbent": incumbent_name,
        "incumbent_pnl": incumbent_pnl,
        "incumbent_fit_pnl": fitted_pnl,
        "incumbent_var": incumbent_var,
        "incumbent_es": incumbent_es,
        "incumbent_gross": gross_hedge_value(incumbent_legs, session.base) / STARTING_NAV,
        "observed": observed,
        "fitted": fitted,
        "alternatives": alternatives,
    }


def monthly_replay(sessions: list[Session], output: Path) -> dict:
    rows = []
    for session in month_openings(sessions):
        _, barbell = matched_portfolios(session.base, STARTING_NAV)
        baseline = hedge_policies(barbell, session.base)["125% gross cap"]
        candidates = {"Capped blend": baseline}
        for menu, (instruments, leg_caps) in HEDGE_SETS.items():
            key = f"ES · {MENU_LABELS[menu]}"
            candidates[key] = optimize_hedge(
                barbell, session.base, session.prior_shocks, instruments, GROSS_CAP, leg_caps
            ).legs

        for name, hedge in candidates.items():
            portfolio = Portfolio(name, (*barbell.positions, *hedge))
            pnl = portfolio.pv_change(session.base, session.realized)
            rows.append((session.as_of, session.realized_on, name, pnl,
                         gross_hedge_value(hedge, session.base) / STARTING_NAV))

    with (output / "monthly_repair_replay.csv").open("w", encoding="utf-8", newline="") as target:
        writer = csv.writer(target, lineterminator="\n")
        writer.writerow(("as_of", "realized_on", "strategy", "pnl_eur", "gross_nav_ratio"))
        for as_of, realized, name, pnl, gross in rows:
            writer.writerow((as_of, realized, name, f"{pnl:.2f}", f"{gross:.8f}"))

    results = []
    for name in dict.fromkeys(row[2] for row in rows):
        cohort = [row for row in rows if row[2] == name]
        losses = [-row[3] for row in cohort]
        _, es = historical_tail(losses, CONFIDENCE)
        results.append({
            "strategy": name,
            "sessions": len(cohort),
            "worst_loss": max(losses),
            "tail_loss": es,
            "average_gross": sum(row[4] for row in cohort) / len(cohort),
        })
    return {"rows": results, "first": str(rows[0][1]), "last": str(rows[-1][1])}


def generate(output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    reference = load_curves(HISTORY)
    curves = reference | load_curves(RECENT_CURVES)
    keyed = {session.realized_on: session for session in calendar_sessions(curves)}
    cases = [case_review(keyed[day], keyed[day].as_of) for day in CASES]
    lead = keyed[next(iter(CASES))]
    stale_case = case_review(lead, max(day for day in curves if day < lead.as_of))
    stale_case["title"] = "Stale snapshot drill"
    monthly = monthly_replay(calendar_sessions(reference), output)

    payload = {"cases": [*cases, stale_case], "monthly": monthly, "menus": MENU_LABELS}
    encoded = json.dumps(payload, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    html = TEMPLATE.read_text(encoding="utf-8").replace("__REVIEW_DATA__", encoded)
    (output / "risk_review.html").write_text(html, encoding="utf-8")

    lines = [
        "# Hedge repair review", "",
        "Historical scenario ES minimized under zero parallel DV01. All alternatives in this table use a 125% gross cap.",
        "All portfolios and limits are illustrative. Source: ECB statistics.", "",
        "| Realized session | Incumbent | Incumbent P&L | Historical VaR | P&L between nodes | Proxy ES | Limited 10Y ES | Unrestricted 10Y ES |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for case in cases:
        proxy, limited, direct = (case["alternatives"][menu][CAPS.index(GROSS_CAP)] for menu in HEDGE_SETS)
        lines.append(
            f'| {case["realized_on"]} | {case["incumbent"]} | {euro(case["incumbent_pnl"])} | '
            f'{euro(case["incumbent_var"])} | {euro(case["incumbent_pnl"] - case["incumbent_fit_pnl"])} | '
            f'{euro(proxy["es"])} | {euro(limited["es"])} | {euro(direct["es"])} |'
        )
    lines.extend([
        "", "## Calendar sample", "",
        "Each row combines one next-session result per month. All policies use a 125% gross cap. "
        "The small sample makes realized tail averages sensitive to individual sessions.", "",
        "| Policy | Sessions | Worst loss | Realized 97.5% ES | Mean gross / NAV |",
        "|---|---:|---:|---:|---:|",
    ])
    for row in monthly["rows"]:
        lines.append(
            f'| {row["strategy"]} | {row["sessions"]} | {euro(row["worst_loss"])} | '
            f'{euro(row["tail_loss"])} | {row["average_gross"]:.2%} |'
        )
    lines.append("")
    (output / "hedge_repair.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("build"))
    args = parser.parse_args()
    generate(args.output)
    print(f"Wrote {args.output / 'risk_review.html'} and the hedge repair audit.")
