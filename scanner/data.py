"""Public Binance candles. No account or API key needed."""
from __future__ import annotations

import time

import pandas as pd
import requests

BASE = "https://data-api.binance.vision/api/v3/klines"


def fetch_klines(symbol: str, interval: str, limit: int = 500, start_ms: int | None = None,
                 closed_only: bool = True) -> pd.DataFrame:
    params = {"symbol": symbol, "interval": interval, "limit": min(limit, 1000)}
    if start_ms is not None:
        params["startTime"] = int(start_ms)
    r = requests.get(BASE, params=params, timeout=15)
    r.raise_for_status()
    rows = r.json()
    df = pd.DataFrame(rows, columns=["open_time", "open", "high", "low", "close", "volume",
                                     "close_time", "qv", "n", "tb", "tq", "x"])
    for c in ["open", "high", "low", "close", "volume"]:
        df[c] = df[c].astype(float)
    df = df[["open_time", "open", "high", "low", "close", "volume", "close_time"]]
    if closed_only and len(df):
        now_ms = int(time.time() * 1000)
        df = df[df["close_time"] < now_ms]  # drop the candle that is still forming
    return df.reset_index(drop=True)


def fetch_range(symbol: str, interval: str, start_ms: int, end_ms: int) -> pd.DataFrame:
    """Page through history for replay mode."""
    parts, cur = [], start_ms
    while cur < end_ms:
        df = fetch_klines(symbol, interval, 1000, start_ms=cur)
        if df.empty:
            break
        parts.append(df)
        nxt = int(df["open_time"].iloc[-1]) + 1
        if nxt <= cur:
            break
        cur = nxt
        time.sleep(0.15)
    if not parts:
        return pd.DataFrame()
    out = pd.concat(parts).drop_duplicates("open_time")
    return out[out["open_time"] < end_ms].reset_index(drop=True)
