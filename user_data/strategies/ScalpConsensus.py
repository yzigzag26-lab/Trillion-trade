"""ScalpConsensus: regime-aware 2-of-N consensus strategy (M5).

* Regime: 15m EMA50 / EMA200 / ADX (see scalp_core/regime.py). Transition and
  unknown regimes never enter. The 1h confirmation rule is not yet specified,
  so it is not applied.
* Voting: only candidates listed in candidate_registry.json (those that passed
  M4) can vote; trend strategies vote only in a trend in its direction,
  mean-reversion strategies only in range; at least 2 independent eligible
  strategies must agree on the same candle close (scalp_core/consensus.py).
* Fail-closed: with fewer than 2 validated candidates (the state after M4 on
  2026-12-10, 0 retained) every candle is NO TRADE.

Paper risk controls (unchanged from M1/M2):

* custom_stake_amount sizes each paper trade so that hitting the stoploss
  loses about 1% of virtual equity, including round-trip fees, capped by
  config stake_amount (330 USDT) and Freqtrade's max_stake.
* protections: cooldown after every exit, stoploss guard, 24h max-drawdown
  stop (3% daily loss limit) and low-profit pair lock.
"""
import importlib.util
import json
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

import numpy as np
import talib.abstract as ta
from pandas import DataFrame
from freqtrade.strategy import IStrategy, merge_informative_pair

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from scalp_core.consensus import LONG, decide, load_candidates  # noqa: E402
from scalp_core.regime import classify_series  # noqa: E402

logger = logging.getLogger(__name__)
REGISTRY_PATH = _HERE / "candidates" / "candidate_registry.json"
CANDIDATE_DIR = _HERE / "candidates"
REGIME_TIMEFRAME = "15m"

RISK_PER_TRADE = 0.01  # 1% of virtual equity at risk per paper trade
ASSUMED_FEE_RATE = 0.001  # Binance spot taker fee per side, used if no fee is given
CANDLES_PER_DAY_5M = 288


def risk_based_stake(equity: float, stoploss: float, fee_rate: float) -> float:
    """Stake whose stoploss loss (price move plus both fees) equals RISK_PER_TRADE of equity."""
    loss_fraction = abs(stoploss) + 2 * fee_rate
    if equity <= 0 or loss_fraction <= 0:
        return 0.0
    return equity * RISK_PER_TRADE / loss_fraction


class ScalpConsensus(IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "5m"
    can_short = False
    process_only_new_candles = True
    startup_candle_count = 600  # 15m EMA200 needs ~600 candles to converge

    minimal_roi = {"0": 0.02}
    stoploss = -0.03

    @property
    def protections(self):
        return [
            # Wait 2 candles (10 min) after any exit before re-entering the same pair.
            {"method": "CooldownPeriod", "stop_duration_candles": 2},
            # 3 stoplosses on any pair within 6h -> pause all entries for 2h.
            {
                "method": "StoplossGuard",
                "lookback_period_candles": 72,
                "trade_limit": 3,
                "stop_duration_candles": 24,
                "only_per_pair": False,
            },
            # Daily loss stop: 3% drawdown over the last 24h -> pause 24h.
            {
                "method": "MaxDrawdown",
                "lookback_period_candles": CANDLES_PER_DAY_5M,
                "trade_limit": 1,
                "stop_duration_candles": CANDLES_PER_DAY_5M,
                "max_allowed_drawdown": 0.03,
            },
            # Lock a pair for 6h if its last 4 trades in 12h are net losing.
            {
                "method": "LowProfitPairs",
                "lookback_period_candles": 144,
                "trade_limit": 4,
                "stop_duration_candles": 72,
                "required_profit": 0.0,
            },
        ]

    def custom_stake_amount(
        self,
        pair: str,
        current_time: datetime,
        current_rate: float,
        proposed_stake: float,
        min_stake: Optional[float],
        max_stake: float,
        leverage: float,
        entry_tag: Optional[str],
        side: str,
        **kwargs,
    ) -> float:
        equity = self.wallets.get_total_stake_amount() if self.wallets else 0.0
        fee = ASSUMED_FEE_RATE
        try:
            fee = float(self.dp._exchange.get_fee(pair)) or ASSUMED_FEE_RATE  # type: ignore[union-attr]
        except Exception:
            pass
        stake = min(risk_based_stake(equity, self.stoploss, fee), proposed_stake, max_stake)
        if min_stake is not None and stake < min_stake:
            return 0.0  # too small to respect 1% risk -> skip the trade
        return stake

    # ---------------------------------------------------------------- registry
    def _registry(self) -> dict:
        try:
            return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
        except Exception as exc:  # missing/corrupt registry -> no candidates -> no entries
            logger.warning("ScalpConsensus: cannot read candidate registry (%s); fail closed", exc)
            return {}

    def informative_pairs(self):
        pairs = self.dp.current_whitelist() if self.dp else []
        return [(pair, REGIME_TIMEFRAME) for pair in pairs]

    # ---------------------------------------------------------------- regime
    def _regime_columns(self, dataframe: DataFrame, pair: str) -> DataFrame:
        dataframe["regime"] = "unknown"
        if not self.dp:
            return dataframe
        try:
            inf = self.dp.get_pair_dataframe(pair=pair, timeframe=REGIME_TIMEFRAME)
        except Exception:
            inf = None
        if inf is None or inf.empty:
            return dataframe
        inf = inf.copy()
        inf["ema50"] = ta.EMA(inf, timeperiod=50)
        inf["ema200"] = ta.EMA(inf, timeperiod=200)
        inf["adx"] = ta.ADX(inf, timeperiod=14)
        # merge_informative_pair only exposes a 15m candle once it has closed.
        merged = merge_informative_pair(dataframe, inf[["date", "ema50", "ema200", "adx"]],
                                        self.timeframe, REGIME_TIMEFRAME, ffill=True)
        merged["regime"] = classify_series(merged[f"ema50_{REGIME_TIMEFRAME}"],
                                           merged[f"ema200_{REGIME_TIMEFRAME}"],
                                           merged[f"adx_{REGIME_TIMEFRAME}"])
        return merged

    # ---------------------------------------------------------------- votes
    def _candidate_votes(self, dataframe: DataFrame, metadata: dict, names: list[str]) -> dict:
        """Run each validated candidate on its own timeframe; return a 'long'/'none'/NaN column per name."""
        votes: dict = {}
        for name in names:
            try:
                spec = importlib.util.spec_from_file_location(f"m5_candidate_{name}", CANDIDATE_DIR / f"{name}.py")
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)  # type: ignore[union-attr]
                strat = getattr(module, name)(self.config)
                strat.dp = self.dp
                strat.wallets = self.wallets
                tf = strat.timeframe
                src = dataframe if tf == self.timeframe else self.dp.get_pair_dataframe(metadata["pair"], tf)
                cand = strat.populate_indicators(src[["date", "open", "high", "low", "close", "volume"]].copy(), metadata)
                cand = strat.populate_entry_trend(cand, metadata)
                cand["vote"] = np.where(cand.get("enter_long", 0) == 1, LONG, "none")
                if tf == self.timeframe:
                    votes[name] = cand["vote"].values
                else:
                    merged = merge_informative_pair(dataframe[["date"]].copy(), cand[["date", "vote"]],
                                                    self.timeframe, tf, ffill=False)
                    votes[name] = merged[f"vote_{tf}"].values  # only the closing candle carries a vote
            except Exception as exc:
                logger.warning("ScalpConsensus: candidate %s unavailable (%s); treated as missing data", name, exc)
        return votes

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        return self._regime_columns(dataframe, metadata.get("pair", ""))

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["enter_long"] = 0
        dataframe["enter_tag"] = None
        candidates = load_candidates(self._registry())
        if len(candidates) < 2 or "regime" not in dataframe:
            # NO TRADE: insufficient validated strategies (TAD section 6).
            return dataframe
        votes = self._candidate_votes(dataframe, metadata, [c.name for c in candidates])
        enter = np.zeros(len(dataframe), dtype=int)
        tags = [None] * len(dataframe)
        regimes = dataframe["regime"].tolist()
        for i in range(len(dataframe)):
            row_votes = {n: col[i] for n, col in votes.items()}
            d = decide(regimes[i], row_votes, candidates, can_short=self.can_short)
            if d.enter and d.direction == LONG:
                enter[i], tags[i] = 1, d.entry_tag
        dataframe["enter_long"] = enter
        dataframe["enter_tag"] = tags
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["exit_long"] = 0
        dataframe["exit_tag"] = None
        return dataframe
