"""Run: python -m scanner.main [--once | --report | --replay DAYS]

Signal only. It never connects to an exchange account and never places orders.
"""
from __future__ import annotations

import argparse
import os
import time
from datetime import datetime, timezone

from . import data, journal, notify
from .setups import add_5m, add_15m, check

PAIRS = os.getenv("SCANNER_PAIRS", "BTCUSDT,ETHUSDT,SOLUSDT,BNBUSDT,XRPUSDT").split(",")
MIN_SCORE = int(os.getenv("SCANNER_MIN_SCORE", "1"))
BALANCE = float(os.getenv("SCANNER_BALANCE", "100"))
DB = os.getenv("SCANNER_DB", "scanner_journal.sqlite")


def _fetch_after(sym: str, start_ms: int):
    return data.fetch_klines(sym, "5m", 1000, start_ms=start_ms)


def scan_once(con) -> int:
    closed = journal.update_open(con, _fetch_after)
    if closed:
        print(f"[journal] {closed} signal(s) closed")
    sent = 0
    for sym in PAIRS:
        try:
            df5 = add_5m(data.fetch_klines(sym, "5m", 300))
            df15 = add_15m(data.fetch_klines(sym, "15m", 600))
        except Exception as e:  # network hiccup: skip this pair this round
            print(f"[{sym}] data error: {e.__class__.__name__}")
            continue
        s = check(sym, df5, df15)
        if s is None or s.score < MIN_SCORE or journal.has_open(con, sym, s.setup):
            continue
        if journal.save(con, s):
            notify.send(notify.format_alert(s, BALANCE))
            sent += 1
    return sent


def loop(con) -> None:
    print(f"Scanner running on {', '.join(PAIRS)}. Signal only, no orders. Ctrl+C to stop.")
    while True:
        now = time.time()
        wait = 300 - (now % 300) + 5  # 5 s after each 5m candle closes
        time.sleep(wait)
        n = scan_once(con)
        print(f"{datetime.now(timezone.utc):%H:%M} UTC scan done, {n} new signal(s)")


def replay(days: int, db_path: str) -> None:
    """Run the same rules over recent history. A sanity check, not proof."""
    if os.path.exists(db_path):
        os.remove(db_path)
    con = journal.connect(db_path)
    end = int(time.time() * 1000)
    start = end - days * 86400 * 1000
    for sym in PAIRS:
        df15 = add_15m(data.fetch_range(sym, "15m", start - 600 * 15 * 60 * 1000, end))
        df5 = add_5m(data.fetch_range(sym, "5m", start - 300 * 5 * 60 * 1000, end))
        df5 = df5[df5["close_time"] < end].reset_index(drop=True)
        busy_until = {}
        for i in range(len(df5)):
            if df5["open_time"].iloc[i] < start:
                continue
            s = check(sym, df5, df15, i)
            if s is None or s.score < MIN_SCORE or busy_until.get(s.setup, -1) >= i:
                continue
            res = journal.resolve(s.entry, s.stop, s.target, df5.iloc[i + 1:])
            journal.save(con, s)
            if res:
                st, px, t = res
                con.execute("UPDATE signals SET status=?,exit_price=?,closed_time=?,pnl_pct=? "
                            "WHERE symbol=? AND setup=? AND candle_time=?",
                            (st, px, t, journal.pnl_after_fees(s.entry, px), sym, s.setup, s.candle_time))
                busy_until[s.setup] = int(df5.index[df5["close_time"] == t][0])
            else:
                busy_until[s.setup] = len(df5)
        con.commit()
        print(f"[replay] {sym} done")
    print(journal.report(con))


def main() -> None:
    ap = argparse.ArgumentParser(description="Signal-only crypto scanner")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--once", action="store_true", help="scan one time and exit")
    g.add_argument("--report", action="store_true", help="print paper results")
    g.add_argument("--replay", type=int, metavar="DAYS", help="run rules over past DAYS")
    a = ap.parse_args()
    if a.replay:
        replay(a.replay, "scanner_replay.sqlite")
        return
    con = journal.connect(DB)
    if a.report:
        print(journal.report(con))
    elif a.once:
        print(f"{scan_once(con)} new signal(s)")
    else:
        loop(con)


if __name__ == "__main__":
    main()
