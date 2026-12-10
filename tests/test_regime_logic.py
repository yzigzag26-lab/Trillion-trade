"""M5 regime detector tests (pure logic, no Freqtrade import)."""
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "user_data" / "strategies"))
from scalp_core.regime import (RANGE, TRANSITION, TREND_DOWN, TREND_UP, UNKNOWN,  # noqa: E402
                               classify_regime, classify_series)


class RegimeTests(unittest.TestCase):
    def test_trend_up(self):
        self.assertEqual(classify_regime(105, 100, 30), TREND_UP)

    def test_trend_down(self):
        self.assertEqual(classify_regime(95, 100, 30), TREND_DOWN)

    def test_range(self):
        self.assertEqual(classify_regime(105, 100, 15), RANGE)
        self.assertEqual(classify_regime(95, 100, 19.99), RANGE)

    def test_transition_zone_is_inclusive(self):
        for adx in (20, 22.5, 25):
            self.assertEqual(classify_regime(105, 100, adx), TRANSITION)

    def test_boundaries(self):
        self.assertEqual(classify_regime(105, 100, 25.0001), TREND_UP)
        self.assertEqual(classify_regime(105, 100, 19.9999), RANGE)

    def test_flat_emas_in_strong_adx_is_transition(self):
        self.assertEqual(classify_regime(100, 100, 40), TRANSITION)

    def test_missing_data_is_unknown(self):
        for args in [(None, 100, 30), (105, float("nan"), 30), (105, 100, None),
                     (105, 100, math.inf), ("x", 100, 30), (105, 100, -1)]:
            self.assertEqual(classify_regime(*args), UNKNOWN, args)

    def test_series(self):
        self.assertEqual(classify_series([105, 95, 1], [100, 100, 1], [30, 30, 22]),
                         [TREND_UP, TREND_DOWN, TRANSITION])


if __name__ == "__main__":
    unittest.main()
