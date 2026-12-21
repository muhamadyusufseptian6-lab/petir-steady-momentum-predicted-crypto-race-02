import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bind import avatar_png, bind_nonce
from strategy import (
    GROSS_CAP,
    PER_COIN_CAP,
    mppm_gamma10,
    order_slices,
    split_gross_scale,
    target_weights,
    trend_score,
)


def series(start: float, hourly: float, n: int = 200) -> list[float]:
    return [start * (1.0 + hourly) ** i for i in range(n)]


class StrategyTests(unittest.TestCase):
    def test_uptrend_scores_positive_downtrend_negative(self) -> None:
        self.assertGreater(trend_score(series(100.0, 0.002)), 0)
        self.assertLess(trend_score(series(100.0, -0.002)), 0)

    def test_flat_market_stays_flat(self) -> None:
        flat = {symbol: [100.0] * 200 for symbol in ("BTC-USD", "ETH-USD", "SOL-USD")}
        self.assertTrue(all(t.weight == 0.0 for t in target_weights(flat)))

    def test_caps_hold_in_a_strong_trend(self) -> None:
        closes = {symbol: series(100.0, -0.004) for symbol in ("BTC-USD", "ETH-USD", "SOL-USD")}
        targets = target_weights(closes)
        self.assertLessEqual(sum(abs(t.weight) for t in targets), GROSS_CAP + 1e-12)
        self.assertTrue(all(abs(t.weight) <= PER_COIN_CAP + 1e-12 for t in targets))
        self.assertTrue(all(t.weight < 0 for t in targets))  # short the downtrend

    def test_split_guards(self) -> None:
        self.assertEqual(split_gross_scale(-0.004), 0.0)
        self.assertAlmostEqual(split_gross_scale(0.004), 1.0 / 3.0)
        self.assertEqual(split_gross_scale(0.0), 1.0)

    def test_mppm_sign_and_variance_penalty(self) -> None:
        self.assertGreater(mppm_gamma10([0.001, 0.001]), 0)
        self.assertLess(mppm_gamma10([0.01, -0.01]), 0)
        self.assertEqual(mppm_gamma10([0.0, 0.0]), 0.0)

    def test_order_slices(self) -> None:
        self.assertEqual(order_slices(100.0), [])
        slices = order_slices(-7000.0)
        self.assertEqual(len(slices), 3)
        self.assertAlmostEqual(sum(slices), -7000.0)
        self.assertTrue(all(abs(s) <= 3000.0 for s in slices))

    def test_bind_nonce_shape(self) -> None:
        nonce = bind_nonce("account-1", "agt_example")
        self.assertRegex(nonce, r"^mf1:[a-z2-7]{40}$")
        self.assertEqual(nonce, bind_nonce("account-1", "agt_example"))

    def test_avatar_is_png(self) -> None:
        self.assertTrue(avatar_png(64).startswith(b"\x89PNG\r\n\x1a\n"))

    def test_mppm_matches_formula(self) -> None:
        returns = [0.002, -0.001]
        expected = 365.0 / -9.0 * math.log(sum((1 + r) ** -9 for r in returns) / 2)
        self.assertAlmostEqual(mppm_gamma10(returns), expected)


if __name__ == "__main__":
    unittest.main()
