"""Run: python -m scanner.main [--once | --report | --replay DAYS]

Signal only. It never connects to an exchange account and never places orders.
"""
from __future__ import annotations

import argparse
import os
import time
from datetime import datetime, timezone

from . import data, journal, notify, improver, sim
from .setups import add_5m, add_15m, check

PAIRS = os.getenv("SCANNER_PAIRS", "BTCUSDT,ETHUSDT,SOLUSDT,BNBUSDT,XRPUSDT").split(",")
MIN_SCORE = int(os.getenv("SCANNER_MIN_SCORE", "1"))
BALANCE = float(os.getenv("SCANNER_BALANCE", "100"))
DB = os.getenv("SCANNER_DB", "scanner_journal.sqlite")


def _fetch_after(sym: str, start_ms: int):
    return data.fetch_klines(sym, "5m", 1000, start_ms=start_ms)


def scan_once(con) -> int:
    st = improver.load_state()
    closed = journal.update_open(con, _fetch_after)
    for c in closed:
        if c["sent"]:
            notify.send(notify.format_exit(c["symbol"], c["setup"], c["status"], c["entry"],
                                           c["exit_price"], c["pnl_pct"], c["closed_time"]))
    if closed:
        for c in improver.learn(journal.closed_frame(con), st):
            notify.send(f"Bot learned: {c}")
        improver.save_state(st)
    sent = 0
    for sym in PAIRS:
        try:
            df5 = add_5m(data.fetch_klines(sym, "5m", 300))
            df15 = add_15m(data.fetch_klines(sym, "15m", 600))
        except Exception as e:  # network hiccup: skip this pair this round
            print(f"[{sym}] data error: {e.__class__.__name__}")
            continue
        s = check(sym, df5, df15, params=st["params"])
        if s is None or journal.has_open(con, sym, s.setup):
            continue
        ok = s.score >= MIN_SCORE and improver.is_allowed(st, sym, s.setup, s.score)
        if journal.save(con, s, sent=ok) and ok:
            notify.send(notify.format_alert(s, BALANCE))
            sent += 1
    return sent


def maybe_tune() -> None:
    st = improver.load_state()
    if not improver.tune_due(st):
        return
    print("[improver] weekly tune starting (takes a few minutes)")
    try:
        changes = improver.tune(st, PAIRS)
    except Exception as e:
        print(f"[improver] tune failed: {e.__class__.__name__}: {e}")
        return
    improver.save_state(st)
    notify.send("Weekly tune:\n" + "\n".join(changes))


def loop(con) -> None:
    print(f"Scanner running on {', '.join(PAIRS)}. Signal only, no orders. Ctrl+C to stop.")
    while True:
        now = time.time()
        wait = 300 - (now % 300) + 5  # 5 s after each 5m candle closes
        time.sleep(wait)
        n = scan_once(con)
        maybe_tune()
        print(f"{datetime.now(timezone.utc):%H:%M} UTC scan done, {n} new signal(s)")


def replay(days: int) -> None:
    """Run the current rules over recent history. A sanity check, not proof."""
    st = improver.load_state()
    start = int(time.time() * 1000) - days * sim.DAY
    rows = []
    for sym, d in sim.load(PAIRS, days).items():
        rows += sim.simulate(sym, d, st["params"], start)
        print(f"[replay] {sym} done")
    import pandas as pd
    df = pd.DataFrame(rows)
    if df.empty:
        print("No signals.")
        return
    print(f"Replay over {days} days (after 0.2% fees)")
    for setup, g in df.groupby("setup"):
        s = sim.summarize(g.to_dict("records"))
        print(f"{setup}: {s['n']} signals, win rate {s['win_rate']*100:.0f}%, "
              f"avg {s['avg']*100:+.2f}%, total {s['total']*100:+.2f}%")


def main() -> None:
    ap = argparse.ArgumentParser(description="Signal-only crypto scanner")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--once", action="store_true", help="scan one time and exit")
    g.add_argument("--report", action="store_true", help="print paper results")
    g.add_argument("--replay", type=int, metavar="DAYS", help="run rules over past DAYS")
    g.add_argument("--tune", action="store_true", help="run the weekly tune now")
    g.add_argument("--improver", action="store_true", help="show what the bot has learned")
    a = ap.parse_args()
    if a.replay:
        replay(a.replay)
        return
    if a.improver:
        print(improver.status(improver.load_state()))
        return
    if a.tune:
        st = improver.load_state()
        st["last_tune"] = 0
        improver.save_state(st)
        maybe_tune()
        print(improver.status(improver.load_state()))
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
