"""Rebuild the M2 dataset from Binance's official public archive (data.binance.vision).

Binance Spot klines only (same exchange, public data, no keys). Use this where
api.binance.com is geo-restricted (HTTP 451) or to cross-check the Supabase copy.

Usage: python scripts/fetch_binance_vision.py --end 2026-12-09 --days 180 \
           --out user_data/data/binance
Writes Freqtrade Feather files: <PAIR>-<tf>.feather with columns
date (datetime64[ns, UTC]), open, high, low, close, volume.
"""
import argparse, concurrent.futures as cf, datetime as dt, io, urllib.request, zipfile
from pathlib import Path
import pandas as pd

PAIRS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT"]
TFS = ["5m", "15m", "1h"]
BASE = "https://data.binance.vision/data/spot"


def urls(sym, tf, start, end):
    out, d = [], dt.date(start.year, start.month, 1)
    first_of_end = dt.date(end.year, end.month, 1)
    while d < first_of_end:
        out.append(f"{BASE}/monthly/klines/{sym}/{tf}/{sym}-{tf}-{d:%Y-%m}.zip")
        d = (d + dt.timedelta(days=32)).replace(day=1)
    while d <= end:
        out.append(f"{BASE}/daily/klines/{sym}/{tf}/{sym}-{tf}-{d:%Y-%m-%d}.zip")
        d += dt.timedelta(days=1)
    return out


def fetch(u):
    try:
        z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(u, timeout=60).read()))
        return pd.read_csv(z.open(z.namelist()[0]), header=None, usecols=range(6))
    except Exception as e:  # noqa: BLE001
        return f"{u}: {e}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--end", required=True, help="last UTC day to include, YYYY-MM-DD")
    ap.add_argument("--days", type=int, default=180)
    ap.add_argument("--out", default="user_data/data/binance")
    a = ap.parse_args()
    end = dt.date.fromisoformat(a.end)
    start = end - dt.timedelta(days=a.days)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    failed = []
    for sym in PAIRS:
        for tf in TFS:
            with cf.ThreadPoolExecutor(12) as ex:
                res = list(ex.map(fetch, urls(sym, tf, start, end)))
            failed += [r for r in res if isinstance(r, str)]
            df = pd.concat([r for r in res if not isinstance(r, str)])
            df.columns = ["date", "open", "high", "low", "close", "volume"]
            df = df[pd.to_numeric(df["date"], errors="coerce").notna()]
            ts = df["date"].astype("int64")
            ts = ts.where(ts < 10**14, ts // 1000)  # archive switched to microseconds in 2025
            df["date"] = pd.to_datetime(ts, unit="ms", utc=True).astype("datetime64[ns, UTC]")
            for c in ["open", "high", "low", "close", "volume"]:
                df[c] = df[c].astype(float)
            df = df.drop_duplicates("date").sort_values("date")
            df = df[df["date"] >= pd.Timestamp(start, tz="UTC")].reset_index(drop=True)
            name = f"{sym[:-4]}_USDT-{tf}.feather"
            df.to_feather(out / name)
            print(name, len(df), df["date"].min(), df["date"].max())
    if failed:
        print("FAILED DOWNLOADS:", *failed, sep="\n")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
