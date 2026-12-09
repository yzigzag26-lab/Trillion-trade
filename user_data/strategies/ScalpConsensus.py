"""M1 safe placeholder strategy.

This class deliberately emits no entries. Regime detection and validated
multi-strategy consensus are implemented in later milestones, after candidate
strategies pass the documented research and holdout gates.
"""
from pandas import DataFrame
from freqtrade.strategy import IStrategy


class ScalpConsensus(IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "5m"
    can_short = False
    process_only_new_candles = True
    startup_candle_count = 210

    minimal_roi = {"0": 0.02}
    stoploss = -0.03

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        # Fail closed: no entries until M3-M6 validation is complete.
        dataframe["enter_long"] = 0
        dataframe["enter_tag"] = None
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["exit_long"] = 0
        dataframe["exit_tag"] = None
        return dataframe
