"""Telegram alerts if TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID are set, else console."""
from __future__ import annotations

import os
from datetime import datetime, timezone, timedelta

import requests

from .setups import Signal, size_for

WAT = timezone(timedelta(hours=1))


def fmt_price(x: float) -> str:
    return f"{x:,.2f}" if x >= 100 else f"{x:,.4f}" if x >= 1 else f"{x:.6f}"


def format_alert(s: Signal, balance: float) -> str:
    risk_amt, notional = size_for(s, balance)
    t = datetime.fromtimestamp((s.candle_time + 5 * 60 * 1000) / 1000, WAT).strftime("%Y-%m-%d %H:%M WAT")
    name = "Uptrend pullback" if s.setup == "uptrend_pullback" else "Range bounce"
    return (
        f"PAPER SIGNAL, not advice\n"
        f"{s.symbol}  {name}  score {s.score}/3\n"
        f"Mood (15m): {s.regime}\n"
        f"Entry ~{fmt_price(s.entry)}\n"
        f"Stop  {fmt_price(s.stop)} (-{s.risk_pct*100:.2f}%)\n"
        f"Target {fmt_price(s.target)} (+{s.reward_pct*100:.2f}%), R:R {s.rr:.1f}\n"
        f"1% risk on {balance:g} USDT: risk {risk_amt:.2f}, position about {notional:.2f} USDT\n"
        f"Why: {s.reasons or 'basic setup only'}\n"
        f"{t}"
    )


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
