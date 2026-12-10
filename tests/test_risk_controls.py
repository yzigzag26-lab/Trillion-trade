"""Static checks that paper risk controls exist (no Freqtrade import needed)."""
import ast
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "user_data" / "config.json").read_text(encoding="utf-8"))
STRATEGY_SRC = (ROOT / "user_data" / "strategies" / "ScalpConsensus.py").read_text(encoding="utf-8")
COMPOSE = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
REQS = (ROOT / "requirements-m1.txt").read_text(encoding="utf-8")


def _load_risk_fn():
    tree = ast.parse(STRATEGY_SRC)
    keep = [n for n in tree.body if (isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant)) or (isinstance(n, ast.FunctionDef) and n.name == "risk_based_stake")]
    ns: dict = {}
    exec(compile(ast.Module(body=keep, type_ignores=[]), "risk", "exec"), ns)
    return ns


class RiskControlTests(unittest.TestCase):
    def test_stake_amount_is_capped_not_unlimited(self):
        self.assertIsInstance(CONFIG["stake_amount"], (int, float))
        self.assertLessEqual(CONFIG["stake_amount"], CONFIG["dry_run_wallet"] / CONFIG["max_open_trades"])

    def test_one_percent_risk_including_fees(self):
        ns = _load_risk_fn()
        self.assertEqual(ns["RISK_PER_TRADE"], 0.01)
        stake = ns["risk_based_stake"](1000.0, -0.03, 0.001)
        loss_at_stop = stake * (0.03 + 2 * 0.001)
        self.assertAlmostEqual(loss_at_stop, 10.0, places=6)
        self.assertEqual(ns["risk_based_stake"](0.0, -0.03, 0.001), 0.0)

    def test_custom_stake_and_protections_defined(self):
        self.assertIn("def custom_stake_amount", STRATEGY_SRC)
        for method in ("CooldownPeriod", "StoplossGuard", "MaxDrawdown", "LowProfitPairs"):
            self.assertIn(f'"method": "{method}"', STRATEGY_SRC)
        self.assertIn('"max_allowed_drawdown": 0.03', STRATEGY_SRC)

    def test_entries_still_fail_closed(self):
        self.assertIn('dataframe["enter_long"] = 0', STRATEGY_SRC)

    def test_docker_image_pinned_to_requirements(self):
        pinned = [l.split("==")[1] for l in REQS.splitlines() if l.startswith("freqtrade==")][0]
        self.assertIn(f"freqtradeorg/freqtrade:{pinned}", COMPOSE)
        self.assertNotIn(":stable", COMPOSE)


if __name__ == "__main__":
    unittest.main(verbosity=2)
