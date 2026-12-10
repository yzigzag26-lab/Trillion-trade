"""The two setups, the score, and the alert levels.

Long-only by design (spot account). In trend_down, transition or unknown, the
scanner stays quiet.
"""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass, asdict

import pandas as pd

from . import indicators as ind

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(_HERE, "..", "user_data", "strategies"))
from scalp_core.regime import classify_regime, TREND_UP, RANGE  # noqa: E402

ROUND_TRIP_FEE = 0.002  # 0.1% in + 0.1% out
MIN_RR = 1.2
PULLBACK = "uptrend_pullback"
BOUNCE = "range_bounce"


@dataclass
class Signal:
    symbol: str
    setup: str
    regime: str
    candle_time: int  # open_time (ms) of the 5m signal candle
    entry: float
    stop: float
    target: float
    score: int
    reasons: str

    @property
    def risk_pct(self) -> float:
        return (self.entry - self.stop) / self.entry

    @property
    def reward_pct(self) -> float:
        return (self.target - self.entry) / self.entry

    @property
    def rr(self) -> float:
        return (self.target - self.entry) / (self.entry - self.stop)

    def to_dict(self) -> dict:
        d = asdict(self)
        d.update(risk_pct=self.risk_pct, reward_pct=self.reward_pct, rr=self.rr)
        return d


def add_5m(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["ema20"] = ind.ema(df["close"], 20)
    df["ema50"] = ind.ema(df["close"], 50)
    df["rsi"] = ind.rsi(df["close"], 14)
    df["atr"] = ind.atr(df, 14)
    df["bb_lo"], df["bb_mid"], df["bb_hi"] = ind.bbands(df["close"], 20, 2.0)
    df["vol_sma"] = df["volume"].rolling(20).mean()
    return df


def add_15m(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["ema50"] = ind.ema(df["close"], 50)
    df["ema200"] = ind.ema(df["close"], 200)
    df["adx"] = ind.adx(df, 14)
    return df


def regime_at(df15: pd.DataFrame, ts_ms: int) -> tuple[str, float]:
    """Regime from the last 15m candle fully closed at ts_ms (no lookahead)."""
    closed = df15[df15["close_time"] < ts_ms]
    if closed.empty:
        return "unknown", float("nan")
    r = closed.iloc[-1]
    return classify_regime(r["ema50"], r["ema200"], r["adx"]), float(r["adx"])


def _score(regime: str, adx: float, vol_ok: bool, reward_pct: float) -> tuple[int, list[str]]:
    pts, why = 0, []
    strong = (regime == TREND_UP and adx > 30) or (regime == RANGE and adx < 15)
    if strong:
        pts += 1; why.append("strong mood")
    if vol_ok:
        pts += 1; why.append("volume up")
    if reward_pct >= 3 * ROUND_TRIP_FEE:
        pts += 1; why.append("room after fees")
    return pts, why


def check(symbol: str, df5: pd.DataFrame, df15: pd.DataFrame, i: int | None = None) -> Signal | None:
    """Check the 5m candle at position i (default: last closed candle)."""
    if i is None:
        i = len(df5) - 1
    if i < 60:
        return None
    c, p = df5.iloc[i], df5.iloc[i - 1]
    ts = int(c["close_time"]) + 1
    regime, adx = regime_at(df15, ts)
    if any(pd.isna(c[k]) for k in ("ema20", "ema50", "rsi", "atr", "bb_lo", "vol_sma")):
        return None
    vol_ok = c["volume"] > 1.2 * c["vol_sma"]
    entry, a = float(c["close"]), float(c["atr"])

    if regime == TREND_UP:
        touched = min(float(c["low"]), float(p["low"])) <= float(c["ema20"]) * 1.001
        if (c["ema20"] > c["ema50"] and touched and c["close"] > c["ema20"] and c["close"] > c["open"]
                and 40 <= c["rsi"] <= 60 and c["rsi"] > p["rsi"]):
            swing_lo = float(df5["low"].iloc[i - 2:i + 1].min())
            stop = min(swing_lo - 0.2 * a, entry - 0.5 * a)
            target = entry + 1.5 * (entry - stop)
            setup = PULLBACK
        else:
            return None
    elif regime == RANGE:
        dipped = float(p["low"]) <= float(p["bb_lo"]) or float(p["close"]) <= float(p["bb_lo"])
        if dipped and p["rsi"] < 30 and c["close"] > c["open"] and c["close"] > p["close"]:
            swing_lo = float(df5["low"].iloc[i - 2:i + 1].min())
            stop = min(swing_lo - 0.3 * a, entry - 0.5 * a)
            target = float(c["bb_mid"])
            setup = BOUNCE
        else:
            return None
    else:
        return None

    if not (stop < entry < target):
        return None
    rr = (target - entry) / (entry - stop)
    if rr < MIN_RR:
        return None
    reward_pct = (target - entry) / entry
    if reward_pct <= ROUND_TRIP_FEE:
        return None  # fees would eat the whole move
    score, why = _score(regime, adx, vol_ok, reward_pct)
    return Signal(symbol, setup, regime, int(c["open_time"]), entry, stop, target, score, ", ".join(why))


def size_for(sig: Signal, balance: float, risk_frac: float = 0.01) -> tuple[float, float]:
    """Risk-based position: lose about risk_frac of balance if the stop hits."""
    risk_amt = balance * risk_frac
    qty = risk_amt / (sig.entry - sig.stop)
    notional = min(qty * sig.entry, balance)  # never more than the whole balance
    return risk_amt, notional
