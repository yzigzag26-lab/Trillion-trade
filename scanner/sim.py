"""Fast historical simulation used by --replay and the weekly tuner."""
from __future__ import annotations

import time

import pandas as pd

from . import data, journal
from .setups import PULLBACK, BOUNCE, add_5m, add_15m, prepare, candidate_mask, signal_at, params_with

DAY = 86_400_000


def load(symbols, days: int) -> dict[str, pd.DataFrame]:
    end = int(time.time() * 1000)
    start = end - days * DAY
    out = {}
    for sym in symbols:
        df15 = add_15m(data.fetch_range(sym, "15m", start - 600 * 15 * 60_000, end))
        df5 = add_5m(data.fetch_range(sym, "5m", start - 300 * 5 * 60_000, end))
        df5 = df5[df5["close_time"] < end].reset_index(drop=True)
        out[sym] = prepare(df5, df15)
    return out


def simulate(sym: str, d: pd.DataFrame, params: dict | None, start_ms: int, end_ms: int | None = None) -> list[dict]:
    """One open signal per setup at a time, same rules as live."""
    P = params_with(params)
    pb, rb = candidate_mask(d, P)
    rows = []
    busy = {PULLBACK: -1, BOUNCE: -1}
    ot = d["open_time"].values
    ct = d["close_time"].values
    for setup, mask in ((PULLBACK, pb), (BOUNCE, rb)):
        for i in mask[mask].index:
            if ot[i] < start_ms or (end_ms is not None and ot[i] >= end_ms) or i <= busy[setup]:
                continue
            s = signal_at(sym, d, i, setup, P)
            if s is None:
                continue
            res = journal.resolve(s.entry, s.stop, s.target, d.iloc[i + 1:i + 1 + journal.MAX_CANDLES + 1])
            if res is None:
                busy[setup] = len(d)
                continue
            st, px, t = res
            busy[setup] = int((ct <= t).nonzero()[0][-1])
            rows.append(dict(symbol=sym, setup=setup, score=s.score, candle_time=s.candle_time,
                             entry=s.entry, stop=s.stop, target=s.target, regime=s.regime, reasons=s.reasons,
                             status=st, exit_price=px, closed_time=t,
                             pnl_pct=journal.pnl_after_fees(s.entry, px)))
    return rows


def summarize(rows: list[dict]) -> dict:
    if not rows:
        return {"n": 0, "win_rate": 0.0, "avg": 0.0, "total": 0.0}
    df = pd.DataFrame(rows)
    return {"n": len(df), "win_rate": float((df["status"] == "win").mean()),
            "avg": float(df["pnl_pct"].mean()), "total": float(df["pnl_pct"].sum())}
