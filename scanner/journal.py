"""SQLite journal: every signal is saved and later scored after fees."""
from __future__ import annotations

import sqlite3
from typing import Iterable

import pandas as pd

from .setups import Signal, ROUND_TRIP_FEE

MAX_CANDLES = 48  # 4 hours of 5m candles, then the signal expires at market

SCHEMA = """
CREATE TABLE IF NOT EXISTS signals (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  symbol TEXT, setup TEXT, regime TEXT, candle_time INTEGER,
  entry REAL, stop REAL, target REAL, score INTEGER, reasons TEXT,
  status TEXT DEFAULT 'open', closed_time INTEGER, exit_price REAL, pnl_pct REAL,
  UNIQUE(symbol, setup, candle_time)
);
"""


def connect(path: str) -> sqlite3.Connection:
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    return con


def has_open(con, symbol: str, setup: str) -> bool:
    return con.execute("SELECT 1 FROM signals WHERE symbol=? AND setup=? AND status='open'",
                       (symbol, setup)).fetchone() is not None


def save(con, s: Signal) -> bool:
    cur = con.execute(
        "INSERT OR IGNORE INTO signals(symbol,setup,regime,candle_time,entry,stop,target,score,reasons)"
        " VALUES(?,?,?,?,?,?,?,?,?)",
        (s.symbol, s.setup, s.regime, s.candle_time, s.entry, s.stop, s.target, s.score, s.reasons))
    con.commit()
    return cur.rowcount == 1


def resolve(entry: float, stop: float, target: float, after: pd.DataFrame):
    """Walk candles after the signal. Stop wins a tie (conservative).
    Returns (status, exit_price, closed_time) or None while still open."""
    for k, (_, c) in enumerate(after.iterrows()):
        if k >= MAX_CANDLES:
            return "expired", float(after.iloc[k - 1]["close"]), int(after.iloc[k - 1]["close_time"])
        if c["low"] <= stop:
            return "loss", stop, int(c["close_time"])
        if c["high"] >= target:
            return "win", target, int(c["close_time"])
    if len(after) >= MAX_CANDLES:
        last = after.iloc[MAX_CANDLES - 1]
        return "expired", float(last["close"]), int(last["close_time"])
    return None


def pnl_after_fees(entry: float, exit_price: float) -> float:
    return (exit_price - entry) / entry - ROUND_TRIP_FEE


def update_open(con, fetch) -> int:
    """fetch(symbol, start_ms) -> 5m candles from start_ms. Returns how many closed."""
    rows = con.execute("SELECT id,symbol,candle_time,entry,stop,target FROM signals WHERE status='open'").fetchall()
    n = 0
    for sid, sym, ct, entry, stop, target in rows:
        after = fetch(sym, ct + 5 * 60 * 1000)
        res = resolve(entry, stop, target, after)
        if res:
            status, px, t = res
            con.execute("UPDATE signals SET status=?,exit_price=?,closed_time=?,pnl_pct=? WHERE id=?",
                        (status, px, t, pnl_after_fees(entry, px), sid))
            n += 1
    con.commit()
    return n


def report(con) -> str:
    df = pd.read_sql_query("SELECT * FROM signals", con)
    if df.empty:
        return "No signals yet."
    lines = ["PAPER results (after 0.2% fees)", ""]
    done = df[df["status"] != "open"]
    for setup, g in df.groupby("setup"):
        d = done[done["setup"] == setup]
        if len(d):
            wr = (d["status"] == "win").mean() * 100
            lines.append(f"{setup}: {len(g)} signals, {len(d)} closed, win rate {wr:.0f}%, "
                         f"avg {d['pnl_pct'].mean()*100:+.2f}% per signal, total {d['pnl_pct'].sum()*100:+.2f}%")
        else:
            lines.append(f"{setup}: {len(g)} signals, none closed yet")
    if len(done):
        lines.append("")
        for sc, g in done.groupby("score"):
            lines.append(f"score {sc}/3: {len(g)} closed, avg {g['pnl_pct'].mean()*100:+.2f}%")
        if len(done) < 30:
            lines.append("")
            lines.append(f"Only {len(done)} closed signals. Too few to trust yet (aim for 30+ per setup).")
    return "\n".join(lines)
