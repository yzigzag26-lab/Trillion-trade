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
from scalp_core.regime import classify_regime, classify_series, TREND_UP, RANGE  # noqa: E402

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


DEFAULT_PARAMS = {
    "pb_touch": 0.001,      # how close the low must get to EMA20 (0.1%)
    "pb_rsi_lo": 40.0,
    "pb_rsi_hi": 60.0,
    "pb_target_r": 1.5,     # target = entry + R x risk
    "pb_stop_atr": 0.2,     # stop buffer below the swing low, in ATR
    "rb_rsi_max": 30.0,
    "rb_stop_atr": 0.3,
    "rb_target_frac": 1.0,  # 1.0 = middle band, 0.7 = 70% of the way there
    "min_rr": MIN_RR,
}


def params_with(overrides: dict | None) -> dict:
    p = dict(DEFAULT_PARAMS)
    if overrides:
        p.update({k: v for k, v in overrides.items() if k in DEFAULT_PARAMS})
    return p


def regime_at(df15: pd.DataFrame, ts_ms: int) -> tuple[str, float]:
    """Regime from the last 15m candle fully closed at ts_ms (no lookahead)."""
    closed = df15[df15["close_time"] < ts_ms]
    if closed.empty:
        return "unknown", float("nan")
    r = closed.iloc[-1]
    return classify_regime(r["ema50"], r["ema200"], r["adx"]), float(r["adx"])


def prepare(df5: pd.DataFrame, df15: pd.DataFrame) -> pd.DataFrame:
    """Attach the 15m regime known at each 5m close (no lookahead)."""
    d = df5.copy()
    d["_ts"] = d["close_time"] + 1
    r = df15[["close_time", "ema50", "ema200", "adx"]].copy()
    r["regime"] = classify_series(r["ema50"], r["ema200"], r["adx"])
    r = r.rename(columns={"close_time": "_r_close", "adx": "adx15"})[["_r_close", "regime", "adx15"]]
    if d.empty or r.empty:
        d["regime"], d["adx15"] = "unknown", float("nan")
        return d
    d = pd.merge_asof(d.sort_values("_ts"), r.sort_values("_r_close"), left_on="_ts", right_on="_r_close",
                      direction="backward", allow_exact_matches=False)
    d["regime"] = d["regime"].fillna("unknown")
    return d.reset_index(drop=True)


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


_NEED = ("ema20", "ema50", "rsi", "atr", "bb_lo", "bb_mid", "vol_sma")


def candidate_mask(d: pd.DataFrame, P: dict) -> tuple[pd.Series, pd.Series]:
    """Fast pre-filter for every row at once. Rows still go through signal_at."""
    ok = d[list(_NEED)].notna().all(axis=1)
    prev_low, prev_rsi = d["low"].shift(), d["rsi"].shift()
    green = d["close"] > d["open"]
    pb = (ok & (d["regime"] == TREND_UP) & (d["ema20"] > d["ema50"])
          & (pd.concat([d["low"], prev_low], axis=1).min(axis=1) <= d["ema20"] * (1 + P["pb_touch"]))
          & (d["close"] > d["ema20"]) & green
          & d["rsi"].between(P["pb_rsi_lo"], P["pb_rsi_hi"]) & (d["rsi"] > prev_rsi))
    pclose, pbb = d["close"].shift(), d["bb_lo"].shift()
    rb = (ok & (d["regime"] == RANGE) & ((prev_low <= pbb) | (pclose <= pbb))
          & (prev_rsi < P["rb_rsi_max"]) & green & (d["close"] > pclose))
    return pb.fillna(False), rb.fillna(False)


def signal_at(symbol: str, d: pd.DataFrame, i: int, setup: str, P: dict) -> Signal | None:
    c = d.iloc[i]
    entry, a = float(c["close"]), float(c["atr"])
    swing_lo = float(d["low"].iloc[max(0, i - 2):i + 1].min())
    if setup == PULLBACK:
        stop = min(swing_lo - P["pb_stop_atr"] * a, entry - 0.5 * a)
        target = entry + P["pb_target_r"] * (entry - stop)
    else:
        stop = min(swing_lo - P["rb_stop_atr"] * a, entry - 0.5 * a)
        target = entry + P["rb_target_frac"] * (float(c["bb_mid"]) - entry)
    if not (stop < entry < target):
        return None
    if (target - entry) / (entry - stop) < P["min_rr"]:
        return None
    reward_pct = (target - entry) / entry
    if reward_pct <= ROUND_TRIP_FEE:
        return None  # fees would eat the whole move
    vol_ok = bool(c["volume"] > 1.2 * c["vol_sma"])
    score, why = _score(c["regime"], float(c["adx15"]), vol_ok, reward_pct)
    return Signal(symbol, setup, c["regime"], int(c["open_time"]), entry, stop, target, score, ", ".join(why))


def check(symbol: str, df5: pd.DataFrame, df15: pd.DataFrame, i: int | None = None,
          params: dict | None = None) -> Signal | None:
    """Check the 5m candle at position i (default: last closed candle)."""
    P = params_with(params)
    if i is None:
        i = len(df5) - 1
    if i < 60:
        return None
    d = prepare(df5.iloc[:i + 1], df15)
    pb, rb = candidate_mask(d, P)
    if pb.iloc[-1]:
        return signal_at(symbol, d, len(d) - 1, PULLBACK, P)
    if rb.iloc[-1]:
        return signal_at(symbol, d, len(d) - 1, BOUNCE, P)
    return None


def size_for(sig: Signal, balance: float, risk_frac: float = 0.01) -> tuple[float, float]:
    """Risk-based position: lose about risk_frac of balance if the stop hits."""
    risk_amt = balance * risk_frac
    qty = risk_amt / (sig.entry - sig.stop)
    notional = min(qty * sig.entry, balance)  # never more than the whole balance
    return risk_amt, notional
