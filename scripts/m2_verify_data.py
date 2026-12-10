"""M2 integrity check for Freqtrade Feather OHLCV files.

Usage: python scripts/m2_verify_data.py user_data/data/binance [--manifest out.json]
Checks: 15 files (5 pairs x 5m/15m/1h), schema, UTC timestamps, ordering,
duplicates, missing candles, OHLCV validity, coverage and cross-timeframe
alignment. Writes SHA-256 per file. Exit code 0 only if every check passes.
"""
import argparse, hashlib, json, sys
from pathlib import Path
import pandas as pd

PAIRS = ["BTC_USDT", "ETH_USDT", "SOL_USDT", "BNB_USDT", "XRP_USDT"]
TFS = {"5m": "5min", "15m": "15min", "1h": "1h"}
COLS = ["date", "open", "high", "low", "close", "volume"]


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check(path: Path, tf: str) -> dict:
    df = pd.read_feather(path)
    r = {"file": path.name, "sha256": sha256(path), "bytes": path.stat().st_size, "rows": len(df)}
    errs = []
    if list(df.columns) != COLS:
        errs.append(f"columns {list(df.columns)}")
    if str(df["date"].dt.tz) != "UTC":
        errs.append("date not UTC")
    if not df["date"].is_monotonic_increasing:
        errs.append("not sorted")
    dup = int(df["date"].duplicated().sum())
    expected = pd.date_range(df["date"].iloc[0], df["date"].iloc[-1], freq=TFS[tf], tz="UTC")
    missing = len(expected.difference(pd.DatetimeIndex(df["date"])))
    off_grid = int((df["date"] != df["date"].dt.floor(TFS[tf])).sum())
    bad_ohlc = int(((df["high"] < df[["open", "close", "low"]].max(axis=1)) | (df["low"] > df[["open", "close", "high"]].min(axis=1))).sum())
    nonpos = int((df[["open", "high", "low", "close"]] <= 0).any(axis=1).sum())
    negvol = int((df["volume"] < 0).sum())
    nans = int(df[COLS].isna().any(axis=1).sum())
    for k, v in dict(duplicates=dup, missing_candles=missing, off_grid=off_grid, bad_ohlc=bad_ohlc,
                     non_positive_price=nonpos, negative_volume=negvol, nan_rows=nans).items():
        r[k] = v
        if v:
            errs.append(f"{k}={v}")
    r["first"] = df["date"].iloc[0].isoformat()
    r["last"] = df["date"].iloc[-1].isoformat()
    r["ok"] = not errs
    r["errors"] = errs
    return r, df


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("datadir")
    ap.add_argument("--manifest")
    a = ap.parse_args()
    d = Path(a.datadir)
    results, ok = [], True
    for pair in PAIRS:
        frames = {}
        for tf in TFS:
            p = d / f"{pair}-{tf}.feather"
            if not p.exists():
                results.append({"file": p.name, "ok": False, "errors": ["missing file"]}); ok = False; continue
            r, frames[tf] = check(p, tf)
            results.append(r); ok &= r["ok"]
        if len(frames) == 3:  # alignment: 15m/1h close equals last 5m close in that bucket
            base = frames["5m"].set_index("date")
            for tf in ("15m", "1h"):
                agg = base.resample(TFS[tf], label="left", closed="left").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
                other = frames[tf].set_index("date")[["open", "high", "low", "close"]]
                common = agg.index.intersection(other.index)
                mism = int((abs(agg.loc[common] - other.loc[common]) > 1e-9).any(axis=1).sum())
                results.append({"file": f"{pair} 5m->{tf} alignment", "compared": len(common), "mismatches": mism, "ok": mism == 0})
                ok &= mism == 0
    for r in results:
        print(("PASS " if r["ok"] else "FAIL ") + json.dumps({k: v for k, v in r.items() if k != "ok"}))
    if a.manifest:
        Path(a.manifest).write_text(json.dumps(results, indent=2) + "\n")
    print("OVERALL", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
