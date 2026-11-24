from dataclasses import replace
from datetime import date
from importlib.util import find_spec
import unittest

from curve_risk.backtest import CONFIDENCE, HISTORY, discounted_cashflows, historical_tail, shock_pnl
from curve_risk.experiment import STARTING_NAV
from curve_risk.hedges import GROSS_CAP, gross_hedge_value, hedge_policies
from curve_risk.market_data import load_curves
from curve_risk.risk import KEY_TENORS, Portfolio, matched_portfolios


@unittest.skipUnless(find_spec("scipy"), "Install requirements-review.txt for hedge optimizer tests.")
class ReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from curve_risk.review import calendar_sessions

        cls.sessions = calendar_sessions(load_curves(HISTORY))
        cls.session = next(row for row in cls.sessions if row.realized_on == date(2022, 8, 30))
        _, cls.barbell = matched_portfolios(cls.session.base, STARTING_NAV)

    def test_optimizer_enforces_caps_and_parallel_neutrality(self):
        from curve_risk.planning import optimize_hedge
        from curve_risk.review import DIRECT_BOND, HEDGE_SETS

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
        from curve_risk.review import HEDGE_SETS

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

    def test_calendar_sample_uses_first_observed_session_of_each_month(self):
        from curve_risk.review import month_openings

        chosen = month_openings(self.sessions)
        self.assertEqual(len(chosen), 72)
        self.assertEqual(chosen[0].realized_on, date(2020, 1, 2))
        for session in chosen:
            day = session.realized_on
            same_month = [
                item for item in self.sessions if item.realized_on.year == day.year
                and item.realized_on.month == day.month
            ]
            self.assertEqual(day, min(item.realized_on for item in same_month))


if __name__ == "__main__":
    unittest.main()
