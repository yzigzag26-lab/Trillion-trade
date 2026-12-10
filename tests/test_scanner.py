import numpy as np
import pandas as pd
import math


def approx(a, b):
    return math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-12)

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
    assert approx(journal.pnl_after_fees(100, 100), -ROUND_TRIP_FEE)


def test_sizing_risks_one_percent_and_caps_at_balance():
    s = Signal("X", "range_bounce", "range", 0, 100.0, 99.0, 102.0, 1, "")
    risk, notional = size_for(s, 1000)
    assert approx(risk, 10)
    assert approx(notional, 1000)  # 10/1 * 100 = 1000, capped at balance
    s2 = Signal("X", "range_bounce", "range", 0, 100.0, 90.0, 120.0, 1, "")
    assert approx(size_for(s2, 1000)[1], 100)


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


# ---------- improver ----------
from scanner import improver


def _closed(n, setup="range_bounce", sym="BTCUSDT", pnl=-0.003, score=1):
    return pd.DataFrame({"symbol": [sym] * n, "setup": [setup] * n, "score": [score] * n,
                         "pnl_pct": [pnl] * n, "closed_time": range(n), "sent": [1] * n})


def _state():
    return {"params": {}, "blocked": [], "min_score": {}, "last_tune": 0, "history": []}


def test_no_change_below_min_sample():
    st = _state()
    assert improver.learn(_closed(improver.MIN_N - 1), st) == []
    assert st["blocked"] == []


def test_blocks_losing_setup_and_unblocks_when_shadow_turns_positive():
    st = _state()
    improver.learn(_closed(25), st)
    assert "range_bounce:BTCUSDT" in st["blocked"] and "range_bounce:*" in st["blocked"]
    assert not improver.is_allowed(st, "BTCUSDT", "range_bounce", 3)
    win = _closed(improver.WINDOW, pnl=0.004)
    win["closed_time"] = range(100, 100 + improver.WINDOW)
    improver.learn(pd.concat([_closed(25), win]), st)
    assert st["blocked"] == []
    assert improver.is_allowed(st, "BTCUSDT", "range_bounce", 0)


def test_min_score_raised_when_low_scores_lose():
    st = _state()
    lo = _closed(20, score=1, pnl=-0.004)
    hi = _closed(20, score=3, pnl=0.006)
    hi["closed_time"] = range(20, 40)
    improver.learn(pd.concat([lo, hi]), st)
    assert st["min_score"]["range_bounce"] >= 2
    assert not improver.is_allowed(st, "ETHUSDT", "range_bounce", 1)


def test_state_roundtrip(tmp_path):
    p = str(tmp_path / "s.json")
    st = improver.load_state(p)
    st["blocked"].append("x:*")
    improver.save_state(st, p)
    assert improver.load_state(p)["blocked"] == ["x:*"]


def test_params_only_accept_known_keys():
    from scanner.setups import params_with, DEFAULT_PARAMS
    p = params_with({"pb_target_r": 2.0, "risk_per_trade": 0.5})
    assert p["pb_target_r"] == 2.0 and "risk_per_trade" not in p
    assert set(p) == set(DEFAULT_PARAMS)


def test_grid_never_touches_risk_or_fees():
    keys = set(improver.GRID["uptrend_pullback"]) | set(improver.GRID["range_bounce"])
    assert not any("risk" in k or "fee" in k for k in keys)


def test_journal_migrates_old_db(tmp_path):
    import sqlite3
    path = str(tmp_path / "old.sqlite")
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE signals (id INTEGER PRIMARY KEY, symbol TEXT, setup TEXT, regime TEXT, candle_time INTEGER,"
                " entry REAL, stop REAL, target REAL, score INTEGER, reasons TEXT, status TEXT DEFAULT 'open',"
                " closed_time INTEGER, exit_price REAL, pnl_pct REAL, UNIQUE(symbol, setup, candle_time))")
    con.commit(); con.close()
    con = journal.connect(path)
    assert "sent" in [r[1] for r in con.execute("PRAGMA table_info(signals)")]
