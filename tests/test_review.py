from dataclasses import replace
from datetime import date
from importlib.util import find_spec
import unittest

from curve_risk.backtest import CONFIDENCE, HISTORY, discounted_cashflows, historical_tail, shock_pnl
from curve_risk.experiment import STARTING_NAV
from curve_risk.hedges import GROSS_CAP, gross_hedge_value, hedge_policies
from curve_risk.market_data import load_curves
from curve_risk.risk import KEY_TENORS, Portfolio, matched_portfolios


@unittest.skipUnless(find_spec("scipy"), "Install the project dependencies for hedge optimizer tests.")
class ReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from curve_risk.review import calendar_sessions

        cls.sessions = calendar_sessions(load_curves(HISTORY))
        cls.session = next(row for row in cls.sessions if row.realized_on == date(2022, 8, 30))
        _, cls.barbell = matched_portfolios(cls.session.base, STARTING_NAV)

    def test_optimizer_enforces_caps_and_parallel_neutrality(self):
        from curve_risk.planning import optimize_hedge
        from curve_risk.planning import DIRECT_BOND, HEDGE_SETS

        session = self.session
        instruments, leg_caps = HEDGE_SETS["limited"]
        plan = optimize_hedge(
            self.barbell, session.base, session.prior_shocks, instruments, GROSS_CAP, leg_caps
        )
        self.assertLessEqual(gross_hedge_value(plan.legs, session.base), GROSS_CAP * STARTING_NAV + 0.01)
        direct = next(leg for leg in plan.legs if leg.bond == DIRECT_BOND)
        self.assertLessEqual(abs(direct.value(session.base)), leg_caps[DIRECT_BOND] * STARTING_NAV + 0.01)
        hedged = Portfolio("Optimized", (*self.barbell.positions, *plan.legs))
        bump_up = hedged.pv_change(session.base, session.base.shift((1,), (1.0,)))
        bump_down = hedged.pv_change(session.base, session.base.shift((1,), (-1.0,)))
        self.assertAlmostEqual((bump_down - bump_up) / 2, 0.0, delta=0.00001)
        flows = discounted_cashflows(hedged, session.base)
        _, independently_repriced_es = historical_tail(
            [-shock_pnl(flows, scenario) for scenario in session.prior_shocks], CONFIDENCE
        )
        self.assertAlmostEqual(plan.expected_shortfall, independently_repriced_es, places=6)

    def test_optimizer_can_match_or_beat_feasible_proxy_blend_in_sample(self):
        from curve_risk.planning import optimize_hedge
        from curve_risk.planning import HEDGE_SETS

        session = self.session
        instruments, _ = HEDGE_SETS["proxy"]
        plan = optimize_hedge(
            self.barbell, session.base, session.prior_shocks, instruments, GROSS_CAP
        )
        blend = hedge_policies(self.barbell, session.base)["125% gross cap"]
        flows = discounted_cashflows(Portfolio("Blend", (*self.barbell.positions, *blend)), session.base)
        _, blend_es = historical_tail(
            [-shock_pnl(flows, scenario) for scenario in session.prior_shocks], CONFIDENCE
        )
        self.assertLessEqual(plan.expected_shortfall, blend_es + 0.001)

    def test_next_session_cannot_change_hedge_plan(self):
        from curve_risk.review import case_review

        session = self.session
        altered = replace(session, realized=session.realized.shift(KEY_TENORS, (25.0, 25.0, 10.0)))
        before, after = (case_review(item, item.as_of) for item in (session, altered))
        proxy_before, proxy_after = (item["alternatives"]["proxy"][1] for item in (before, after))
        self.assertEqual(proxy_before["es"], proxy_after["es"])
        self.assertEqual(proxy_before["trades"], proxy_after["trades"])
        self.assertNotEqual(proxy_before["next_pnl"], proxy_after["next_pnl"])

    def test_stale_snapshot_withholds_risk_and_repair(self):
        from curve_risk.review import case_review

        review = case_review(self.session, date(2022, 8, 26))
        self.assertEqual(review["status"], "withheld")
        self.assertNotIn("incumbent_pnl", review)
        self.assertNotIn("alternatives", review)

    def test_recent_case_is_a_var_exception_inside_loss_limit(self):
        from curve_risk.review import RECENT_CURVES, calendar_sessions, case_review

        curves = load_curves(HISTORY) | load_curves(RECENT_CURVES)
        review_date = date(2026, 9, 14)
        session = next(row for row in calendar_sessions(curves) if row.realized_on == review_date)
        review = case_review(session, session.as_of)
        self.assertEqual(review["status"], "var_exception")
        self.assertLess(review["incumbent_var"], -review["incumbent_pnl"])
        self.assertLess(-review["incumbent_pnl"], review["loss_limit"])
        self.assertLess(abs(review["incumbent_fit_pnl"]), 100)

    def test_replay_emits_each_policy_for_each_session(self):
        from curve_risk.validation import POLICIES, replay

        sessions = self.sessions[:3]
        marks = replay(sessions)
        self.assertEqual(len(marks), 3 * len(POLICIES))
        self.assertTrue(all(row.turnover_eur == 0 for row in marks[:len(POLICIES)]))
        self.assertTrue(any(row.turnover_eur > 0 for row in marks[len(POLICIES):]))
        for session in sessions:
            rows = [row for row in marks if row.realized_on == session.realized_on]
            self.assertEqual(set(row.policy for row in rows), set(POLICIES))
            self.assertTrue(all(row.as_of < row.realized_on for row in rows))
            self.assertTrue(all(row.gross_ratio <= GROSS_CAP + 1e-9 for row in rows))

    def test_cost_stress_charges_only_the_hedge_value_traded(self):
        from curve_risk.hedges import hedge_turnover_value
        from curve_risk.risk import Bond, Position
        from curve_risk.validation import ReplayMark, cost_sensitivity

        curve = self.session.base
        short, medium, long = Bond(2, 0.02), Bond(5, 0.03), Bond(10, 0.035)
        old = (Position(short, -100), Position(medium, 50))
        new = (Position(long, 30), Position(medium, -10), Position(medium, -15))
        expected_turnover = 100 * short.price(curve) + 75 * medium.price(curve) + 30 * long.price(curve)
        self.assertAlmostEqual(hedge_turnover_value(old, new, curve), expected_turnover)
        self.assertEqual(hedge_turnover_value(old, old, curve), 0.0)

        marks = [ReplayMark(self.session.as_of, self.session.realized_on, "blend", -500, 1.25, 100_000)]
        levels = cost_sensitivity(marks)
        self.assertEqual([level["cost_bp"] for level in levels], [0, 2, 5, 10])
        for level, expected in zip(levels, (500, 520, 550, 600)):
            self.assertAlmostEqual(level["tail_loss"], expected)
            self.assertAlmostEqual(level["worst_loss"], expected)

    def test_bootstrap_uses_empirical_tail_weights_and_paired_dates(self):
        import numpy as np

        from curve_risk.validation import paired_es_interval, tail_average

        losses = np.arange(100, dtype=float)
        _, expected = historical_tail(losses.tolist(), CONFIDENCE)
        self.assertAlmostEqual(float(tail_average(losses)), expected)
        for bound in paired_es_interval(losses.tolist(), (losses + 5).tolist()):
            self.assertAlmostEqual(bound, 5)


if __name__ == "__main__":
    unittest.main()
