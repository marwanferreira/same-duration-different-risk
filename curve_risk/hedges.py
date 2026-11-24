"""Construct comparable hedge policies for a constant-maturity bond portfolio."""

from collections import defaultdict
from math import fsum

from .risk import Bond, Portfolio, Position, SpotCurve, five_year_hedge, key_rate_dv01, parallel_risk

# The 8Y issue has partial exposure to the 10Y node. It provides a hedge
# without mirroring the 10Y holding or its terminal payment.
LADDER = (Bond(2, 0.030), Bond(5, 0.040), Bond(8, 0.035))
DIRECT_BOND = Bond(10, 0.035)
GROSS_CAP = 1.25


def key_rate_hedge(
    portfolio: Portfolio,
    curve: SpotCurve,
    *,
    hedge_curve: SpotCurve | None = None,
    instruments: tuple[Bond, ...] = LADDER,
) -> tuple[Position, ...]:
    """Neutralize three key nodes using a ladder priced on the hedge curve."""
    if hedge_curve is None:
        hedge_curve = curve
    residual = list(key_rate_dv01(portfolio, curve))
    hedges = []
    # At the chosen nodes, issues maturing at or before a node have zero
    # sensitivity to the next node. Solve from the long end back to 2Y.
    for index in reversed(range(len(instruments))):
        bond = instruments[index]
        unit = Portfolio("Unit hedge", (Position(bond, 1_000_000),))
        sensitivities = key_rate_dv01(unit, hedge_curve)
        lots = -residual[index] / sensitivities[index]
        hedges.append(Position(bond, lots * unit.positions[0].face))
        for bucket, sensitivity in enumerate(sensitivities):
            residual[bucket] += lots * sensitivity
    return tuple(reversed(hedges))


def capped_hedge(
    parallel: Position, key_rate: tuple[Position, ...], curve: SpotCurve, budget: float
) -> tuple[Position, ...]:
    """Move as far from the 5Y hedge toward the key-rate hedge as the cap allows."""
    if gross_hedge_value((parallel,), curve) > budget:
        raise ValueError("The parallel hedge exceeds the gross budget.")
    if gross_hedge_value(key_rate, curve) <= budget:
        return key_rate

    low, high = 0.0, 1.0
    hedge = (parallel,)
    while high - low > 1e-10:
        weight = (low + high) / 2
        candidate = tuple(
            Position(leg.bond, weight * leg.face + (
                (1 - weight) * parallel.face if leg.bond == parallel.bond else 0
            ))
            for leg in key_rate
        )
        if gross_hedge_value(candidate, curve) <= budget:
            low, hedge = weight, candidate
        else:
            high = weight
    return hedge


def hedge_policies(barbell: Portfolio, curve: SpotCurve) -> dict[str, tuple[Position, ...]]:
    dv01 = parallel_risk(barbell, curve).dv01
    parallel = five_year_hedge(dv01, curve)
    key_rate = key_rate_hedge(barbell, curve)
    budget = GROSS_CAP * barbell.value(curve)
    return {
        "Unhedged": (),
        "5Y DV01 hedge": (parallel,),
        "125% gross cap": capped_hedge(parallel, key_rate, curve, budget),
        "Key-rate hedge": key_rate,
    }


def gross_hedge_value(hedge: tuple[Position, ...], curve: SpotCurve) -> float:
    return fsum(abs(position.value(curve)) for position in hedge)


def hedge_turnover_value(
    previous: tuple[Position, ...], current: tuple[Position, ...], curve: SpotCurve
) -> float:
    """Mark gross changes in signed hedge face amounts at as-of prices."""
    changes: dict[Bond, float] = defaultdict(float)
    for position in previous:
        changes[position.bond] -= position.face
    for position in current:
        changes[position.bond] += position.face
    return fsum(abs(face) * bond.price(curve) for bond, face in changes.items())
