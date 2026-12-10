"""Telegram alerts if TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID are set, else console."""
from __future__ import annotations

import os
from datetime import datetime, timezone, timedelta

import requests

from .setups import Signal, size_for

WAT = timezone(timedelta(hours=1))


def fmt_price(x: float) -> str:
    return f"{x:,.2f}" if x >= 100 else f"{x:,.4f}" if x >= 1 else f"{x:.6f}"


ENTRY_WINDOW_MIN = 10     # skip the trade if you can't enter within this time
MAX_HOLD_MIN = 4 * 60     # matches journal.MAX_CANDLES (48 x 5m)


def wat(ms: int, fmt: str = "%H:%M WAT") -> str:
    return datetime.fromtimestamp(ms / 1000, WAT).strftime(fmt)


def format_alert(s: Signal, balance: float) -> str:
    risk_amt, notional = size_for(s, balance)
    start = s.candle_time + 5 * 60 * 1000  # signal candle has closed
    t = wat(start, "%Y-%m-%d %H:%M WAT")
    enter_by = wat(start + ENTRY_WINDOW_MIN * 60_000)
    exit_by = wat(start + MAX_HOLD_MIN * 60_000, "%H:%M WAT (%d %b)")
    name = "Uptrend pullback" if s.setup == "uptrend_pullback" else "Range bounce"
    return (
        f"PAPER SIGNAL, not advice\n"
        f"{s.symbol}  {name}  score {s.score}/3\n"
        f"Mood (15m): {s.regime}\n"
        f"Entry ~{fmt_price(s.entry)}\n"
        f"Stop  {fmt_price(s.stop)} (-{s.risk_pct*100:.2f}%)\n"
        f"Target {fmt_price(s.target)} (+{s.reward_pct*100:.2f}%), R:R {s.rr:.1f}\n"
        f"1% risk on {balance:g} USDT: risk {risk_amt:.2f}, position about {notional:.2f} USDT\n"
        f"Enter now, by {enter_by} at the latest\n"
        f"Exit at stop or target; if neither hits, sell by {exit_by}\n"
        f"Why: {s.reasons or 'basic setup only'}\n"
        f"Signal time: {t}"
    )


def format_exit(symbol: str, setup: str, status: str, entry: float, exit_price: float,
                pnl_pct: float, closed_time: int) -> str:
    what = {"win": "TARGET HIT", "loss": "STOP HIT", "expired": "TIME UP, sell now"}.get(status, status)
    name = "Uptrend pullback" if setup == "uptrend_pullback" else "Range bounce"
    return (f"EXIT {symbol} {name}: {what}\n"
            f"Entry {fmt_price(entry)} -> exit {fmt_price(exit_price)}, {pnl_pct*100:+.2f}% after fees\n"
            f"{wat(closed_time + 1, '%Y-%m-%d %H:%M WAT')}")


def send(text: str) -> None:
    token, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if token and chat:
        try:
            requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                          json={"chat_id": chat, "text": text}, timeout=15).raise_for_status()
            return
        except requests.RequestException as e:
            print(f"[telegram failed: {e.__class__.__name__}] falling back to console")
    print(text)
    print("-" * 40)
