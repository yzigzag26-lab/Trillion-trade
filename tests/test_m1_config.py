"""Dependency-free safety checks for the M1 paper configuration."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "user_data" / "config.json"
EXPECTED_PAIRS = ["BTC/USDT", "ETH/USDT", "SOL/USDT", "BNB/USDT", "XRP/USDT"]


class M1ConfigTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))

    def test_dry_run_is_mandatory(self):
        self.assertIs(self.config.get("dry_run"), True)

    def test_spot_only(self):
        self.assertEqual(self.config.get("trading_mode"), "spot")

    def test_fixed_pair_whitelist(self):
        self.assertEqual(self.config["exchange"]["pair_whitelist"], EXPECTED_PAIRS)
        self.assertEqual(self.config["pairlists"][0]["method"], "StaticPairList")

    def test_m1_runtime_limits(self):
        self.assertEqual(self.config["timeframe"], "5m")
        self.assertEqual(self.config["max_open_trades"], 3)
        self.assertEqual(self.config["dry_run_wallet"], 1000)

    def test_no_exchange_credentials(self):
        exchange = self.config["exchange"]
        self.assertEqual(exchange.get("key", ""), "")
        self.assertEqual(exchange.get("secret", ""), "")

    def test_remote_controls_disabled_for_m1(self):
        # Keep unused sections absent: current Freqtrade schema requires
        # credentials for Telegram and API server configuration objects even
        # when their enabled flag is false.
        self.assertFalse(self.config.get("telegram", {}).get("enabled", False))
        self.assertFalse(self.config.get("api_server", {}).get("enabled", False))


if __name__ == "__main__":
    unittest.main(verbosity=2)
