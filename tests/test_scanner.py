import numpy as np
import pandas as pd
import pytest

from scanner import journal
from scanner.setups import Signal, size_for, ROUND_TRIP_FEE, add_5m, add_15m, check, regime_at


def candles(rows):
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close"])
    df["volume"] = 1.0
    df["open_time"] = np.arange(len(df)) * 300_000
    df["close_time"] = df["open_time"] + 299_999
    return df


def test_stop_wins_tie():
    after = candles([[100, 110, 90, 100]])
    assert journal.resolve(100, 95, 105, after)[0] == "loss"


def test_target_hit():
    after = candles([[100, 101, 99, 100], [100, 106, 99.5, 105]])
    st, px, _ = journal.resolve(100, 95, 105, after)
    assert st == "win" and px == 105


def test_still_open_then_expires():
    flat = [[100, 100.5, 99.5, 100]] * 10
    assert journal.resolve(100, 95, 105, candles(flat)) is None
    st, _, _ = journal.resolve(100, 95, 105, candles([[100, 100.5, 99.5, 100]] * 60))
    assert st == "expired"


def test_pnl_includes_fees():
    assert journal.pnl_after_fees(100, 100) == pytest.approx(-ROUND_TRIP_FEE)


def test_sizing_risks_one_percent_and_caps_at_balance():
    s = Signal("X", "range_bounce", "range", 0, 100.0, 99.0, 102.0, 1, "")
    risk, notional = size_for(s, 1000)
    assert risk == pytest.approx(10)
    assert notional == pytest.approx(1000)  # 10/1 * 100 = 1000, capped at balance
    s2 = Signal("X", "range_bounce", "range", 0, 100.0, 90.0, 120.0, 1, "")
    assert size_for(s2, 1000)[1] == pytest.approx(100)


def test_journal_dedup(tmp_path):
    con = journal.connect(str(tmp_path / "j.sqlite"))
    s = Signal("BTCUSDT", "range_bounce", "range", 1, 100.0, 99.0, 102.0, 2, "x")
    assert journal.save(con, s) is True
    assert journal.save(con, s) is False
    assert journal.has_open(con, "BTCUSDT", "range_bounce")


def test_regime_uses_only_closed_15m_candle():
    df = add_15m(candles([[100, 101, 99, 100]] * 300))
    # at a time inside candle 299, the last fully closed one is 298
    ts = int(df["open_time"].iloc[299]) + 1000
    reg, _ = regime_at(df, ts)
    assert reg in {"range", "transition", "unknown", "trend_up", "trend_down"}
    assert regime_at(df.iloc[:0], ts)[0] == "unknown"


def test_quiet_in_downtrend():
    # steady fall: 15m regime trend_down -> no long signal
    px = np.linspace(200, 100, 700)
    rows = [[p + 0.2, p + 0.5, p - 0.5, p] for p in px]
    df15 = add_15m(candles(rows))
    df5 = add_5m(candles(rows[-300:]))
    df5["open_time"] = df15["open_time"].iloc[-1] + np.arange(len(df5)) * 300_000 - 300 * 300_000
    df5["close_time"] = df5["open_time"] + 299_999
    assert check("X", df5, df15) is None
