"""M5 consensus tests: trend, range, transition, conflicts, missing data, insufficient strategies."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "user_data" / "strategies"))
from scalp_core.consensus import Candidate, decide, load_candidates  # noqa: E402

T1 = Candidate("TrendA", "trend", 1, "ema-cross")
T2 = Candidate("TrendB", "trend", 2, "adx-breakout")
T3 = Candidate("TrendC", "trend", 3, "ema-cross")  # same family as TrendA
M1 = Candidate("RevA", "mean_reversion", 1, "bollinger")
M2 = Candidate("RevB", "mean_reversion", 2, "rsi")
ALL = [T1, T2, T3, M1, M2]


class ConsensusTests(unittest.TestCase):
    def test_trend_consensus_enters_with_highest_priority_tag(self):
        d = decide("trend_up", {"TrendA": "long", "TrendB": "long"}, [T1, T2])
        self.assertTrue(d.enter)
        self.assertEqual(d.direction, "long")
        self.assertEqual(d.entry_tag, "consensus:TrendA+1")
        self.assertEqual(sorted(d.agreeing), ["TrendA", "TrendB"])

    def test_mean_reversion_cannot_vote_in_trend(self):
        d = decide("trend_up", {"TrendA": "long", "RevA": "long", "RevB": "long"}, ALL)
        self.assertFalse(d.enter)
        self.assertIn("not eligible in trend_up", d.excluded["RevA"])

    def test_range_consensus_uses_mean_reversion_only(self):
        d = decide("range", {"RevA": "long", "RevB": "long", "TrendA": "long"}, ALL)
        self.assertTrue(d.enter)
        self.assertEqual(sorted(d.agreeing), ["RevA", "RevB"])
        self.assertIn("not eligible in range", d.excluded["TrendA"])

    def test_trend_cannot_enter_in_range(self):
        d = decide("range", {"TrendA": "long", "TrendB": "long"}, [T1, T2])
        self.assertFalse(d.enter)

    def test_transition_and_unknown_never_enter(self):
        for regime in ("transition", "unknown"):
            d = decide(regime, {"TrendA": "long", "TrendB": "long", "RevA": "long", "RevB": "long"}, ALL)
            self.assertFalse(d.enter, regime)
            self.assertIn(regime, d.reason)

    def test_downtrend_blocks_long_votes(self):
        d = decide("trend_down", {"TrendA": "long", "TrendB": "long"}, [T1, T2])
        self.assertFalse(d.enter)
        self.assertIn("against trend_down", d.excluded["TrendA"])

    def test_short_consensus_blocked_on_spot(self):
        d = decide("trend_down", {"TrendA": "short", "TrendB": "short"}, [T1, T2], can_short=False)
        self.assertFalse(d.enter)
        self.assertIn("shorting disabled", d.reason)

    def test_conflicting_votes_no_entry(self):
        d = decide("range", {"RevA": "long", "RevB": "short"}, [M1, M2])
        self.assertFalse(d.enter)
        self.assertIn("conflicting", d.reason)

    def test_missing_data_excludes_candidate(self):
        for missing in ({"TrendA": "long"}, {"TrendA": "long", "TrendB": None},
                        {"TrendA": "long", "TrendB": float("nan")}, {"TrendA": "long", "TrendB": "garbage"}):
            d = decide("trend_up", missing, [T1, T2])
            self.assertFalse(d.enter, missing)
            self.assertEqual(d.excluded.get("TrendB"), "missing data")

    def test_single_vote_is_not_consensus(self):
        d = decide("trend_up", {"TrendA": "long", "TrendB": "none"}, [T1, T2])
        self.assertFalse(d.enter)
        self.assertEqual(d.excluded["TrendB"], "no signal")

    def test_correlated_variants_count_once(self):
        d = decide("trend_up", {"TrendA": "long", "TrendC": "long"}, [T1, T3])
        self.assertFalse(d.enter)
        self.assertIn("independent", d.reason)

    def test_insufficient_eligible_strategies(self):
        self.assertFalse(decide("trend_up", {"TrendA": "long"}, [T1]).enter)
        d = decide("trend_up", {}, [])
        self.assertFalse(d.enter)
        self.assertIn("insufficient", d.reason)

    def test_load_candidates_skips_malformed(self):
        reg = {"candidates": [
            {"strategy": "A", "style": "trend", "priority": 2},
            {"strategy": "B", "style": "momentum??", "priority": 1},
            {"strategy": "C", "priority": 1},
            {"strategy": "D", "style": "mean_reversion", "priority": "x"},
            {"strategy": "E", "style": "mean_reversion", "priority": 1, "logic_family": "bb"},
        ]}
        names = [c.name for c in load_candidates(reg)]
        self.assertEqual(names, ["E", "A"])

    def test_current_registry_is_fail_closed(self):
        registry = json.loads((ROOT / "user_data/strategies/candidates/candidate_registry.json").read_text())
        cands = load_candidates(registry)
        self.assertLess(len(cands), 2, "M4 retained 0 candidates; consensus must be NO TRADE")
        d = decide("trend_up", {c.name: "long" for c in cands}, cands)
        self.assertFalse(d.enter)


if __name__ == "__main__":
    unittest.main()
