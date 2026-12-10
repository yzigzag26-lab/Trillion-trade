"""Weekly walk-forward tune for the Cloudflare scanner. Runs on GitHub Actions.

Reads the improver state from Supabase, runs scanner.improver.tune() on public
Binance data, writes any adopted settings back, logs the result and sends it to
Telegram. Needs env: SUPABASE_URL, SUPABASE_SERVICE_KEY (+ optional TELEGRAM_*).
"""
from __future__ import annotations

import os
import sys

import requests

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from scanner import improver, notify  # noqa: E402

PAIRS = os.getenv("SCANNER_PAIRS", "BTCUSDT,ETHUSDT,SOLUSDT,BNBUSDT,XRPUSDT").split(",")


def _rest():
    url = os.environ["SUPABASE_URL"].rstrip("/") + "/rest/v1"
    key = os.environ["SUPABASE_SERVICE_KEY"]
    h = {"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    return url, h


def main() -> None:
    url, h = _rest()
    r = requests.get(f"{url}/scanner_state?id=eq.1&select=params,blocked,min_score,last_tune", headers=h, timeout=30)
    r.raise_for_status()
    row = (r.json() or [{}])[0]
    st = {"params": row.get("params") or {}, "blocked": row.get("blocked") or [],
          "min_score": row.get("min_score") or {}, "last_tune": row.get("last_tune") or 0, "history": []}
    changes = improver.tune(st, PAIRS)
    requests.patch(f"{url}/scanner_state?id=eq.1", headers=h, timeout=30,
                   json={"params": st["params"], "last_tune": st["last_tune"]}).raise_for_status()
    if changes:
        requests.post(f"{url}/scanner_history", headers=h, timeout=30,
                      json=[{"change": c} for c in changes]).raise_for_status()
    notify.send("Weekly tune:\n" + "\n".join(changes))
    print("\n".join(changes))


if __name__ == "__main__":
    main()
