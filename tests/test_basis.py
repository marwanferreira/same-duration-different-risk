from dataclasses import replace
from datetime import date, timedelta
import unittest

from curve_risk.backtest import LOOKBACK
from curve_risk.basis import (
    Attribution,
    BasisMark,
    CurvePair,
    align_curves,
    attribute,
    cashflows,
    evaluate_basis,
    factor_move,
    load_basis,
    peak_joint_exceptions,
    portfolios,
)
from curve_risk.market_data import HISTORY, RECENT_CURVES, load_curves
from curve_risk.risk import KEY_TENORS, key_rate_dv01


class BasisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        study_date = date(2026, 10, 2)
        benchmark = load_curves(HISTORY) | load_curves(RECENT_CURVES)
        dates = [day for day in sorted(benchmark) if day <= study_date][-LOOKBACK - 2:]
        cls.pairs = load_basis({day: benchmark[day] for day in dates})
        cls.realized_on = dates[-1]
        cls.base = cls.pairs[dates[-2]]
        cls.realized = cls.pairs[dates[-1]]
        cls.book, cls.hedge = portfolios(cls.base)
        cls.flows = cashflows(cls.base, cls.book, cls.hedge)

    def test_mixed_curve_hedge_offsets_benchmark_key_rates(self):
        book_dv01 = key_rate_dv01(self.book, self.base.broad)
        hedge_dv01 = key_rate_dv01(self.hedge, self.base.aaa)
        for holding, hedge in zip(book_dv01, hedge_dv01):
            self.assertAlmostEqual(holding + hedge, 0.0, places=6)
        self.assertGreater(sum(book_dv01), 40_000)

    def test_attribution_reconciles_to_direct_bond_repricing(self):
        result = attribute(self.flows, factor_move(self.base, self.realized))
        direct = self.book.pv_change(self.base.broad, self.realized.broad)
        direct += self.hedge.pv_change(self.base.aaa, self.realized.aaa)
        self.assertAlmostEqual(result.total, direct, places=6)
        self.assertAlmostEqual(result.benchmark + result.basis, direct, places=6)

    def test_pure_basis_shift_does_not_move_the_aaa_hedge(self):
        stressed = replace(self.base, broad=self.base.broad.shift((1,), (25.0,)))
        result = attribute(self.flows, factor_move(self.base, stressed))
        self.assertAlmostEqual(result.benchmark, 0, places=6)
        self.assertLess(result.basis, -1_000_000)

    def test_parallel_benchmark_shift_holds_basis_fixed(self):
        stressed = CurvePair(
            self.base.aaa.shift((1,), (30.0,)),
            self.base.broad.shift((1,), (30.0,)),
        )
        result = attribute(self.flows, factor_move(self.base, stressed))
        self.assertAlmostEqual(result.basis, 0, places=6)

    def test_realized_shocks_do_not_enter_either_var_forecast(self):
        revised = self.pairs.copy()
        revised[self.realized_on] = replace(self.realized, broad=self.realized.broad.shift(KEY_TENORS, (20, 40, 60)))
        before, after = evaluate_basis(self.pairs)[0], evaluate_basis(revised)[0]
        self.assertLess(before.as_of, before.realized_on)
        self.assertEqual(before.rate_only_var, after.rate_only_var)
        self.assertEqual(before.joint_var, after.joint_var)
        self.assertNotEqual(before.attribution.total, after.attribution.total)
        self.assertGreater(before.joint_var, before.rate_only_var)

    def test_exception_window_is_full_and_breaks_ties_by_first_date(self):
        start = date(2026, 1, 1)
        marks = [
            BasisMark(
                start + timedelta(days=index), start + timedelta(days=index + 1),
                -loss, Attribution(0, -loss, -loss), 0, 2,
            )
            for index, loss in enumerate((1, 3, 4, 2, 5))
        ]
        window = peak_joint_exceptions(marks, sessions=3)
        self.assertEqual(window.exceptions, 2)
        self.assertEqual(window.first, start + timedelta(days=1))
        self.assertEqual(window.last, start + timedelta(days=3))
        with self.assertRaises(ValueError):
            peak_joint_exceptions(marks, sessions=6)

    def test_missing_broad_mark_is_rejected(self):
        with self.assertRaisesRegex(ValueError, str(self.realized_on)):
            align_curves({self.realized_on: self.realized.aaa}, {})


if __name__ == "__main__":
    unittest.main()
