# Signal-only scanner

The scanner watches the market and sends alerts. It never logs in to an exchange and never places orders. You decide every trade yourself.

## What it does

Every 5 minutes, just after a 5m candle closes:

1. Pulls public 5m and 15m candles for BTC, ETH, SOL, BNB and XRP (USDT). No API key needed.
2. Reads the market's mood from the last closed 15m candle, using the M5 regime code (EMA50, EMA200, ADX).
3. Looks for two long-only setups:
   - **Uptrend pullback** (mood `trend_up`): 5m EMA20 above EMA50, the price dips to EMA20, closes back above it on a green candle, RSI 40 to 60 and rising. Stop below the last 3 lows, target 1.5x the risk.
   - **Range bounce** (mood `range`): the previous candle touched the lower Bollinger Band with RSI under 30, the current candle closes green and higher. Target is the middle band.
   - In `trend_down`, `transition` or `unknown` it stays quiet.
4. Skips any signal with reward/risk under 1.2 or a target smaller than the fees.
5. Scores it out of 3: strong mood, volume above 1.2x its average, target at least 3x the fees.
6. Sends the alert (Telegram, or the console), saves it to a SQLite journal, and later marks it win, loss or expired (after 4 hours) with 0.2% fees taken off. If the stop and target are hit in the same candle, it counts as a loss.

## Run it

```bash
pip install pandas numpy requests
python -m scanner.main            # run forever
python -m scanner.main --once     # one scan
python -m scanner.main --report   # paper results so far
python -m scanner.main --replay 30  # same rules over the past 30 days (sanity check, not proof)
```

Settings (environment variables):

| Variable | Default | Meaning |
|---|---|---|
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | unset | send alerts to Telegram; console if unset |
| `SCANNER_PAIRS` | `BTCUSDT,ETHUSDT,SOLUSDT,BNBUSDT,XRPUSDT` | coins to watch |
| `SCANNER_MIN_SCORE` | `1` | skip alerts below this score |
| `SCANNER_BALANCE` | `100` | balance used for the 1% risk sizing line |
| `SCANNER_DB` | `scanner_journal.sqlite` | journal file |

Binance's minimum order is about 5 USDT, so a 3 USDT account cannot place most of these trades anyway. Treat it as paper.

## First replay (2026-12-10, past 30 days, 5 pairs)

| Setup | Signals | Win rate | Avg per signal after fees | Total |
|---|---|---|---|---|
| Range bounce | 104 | 26% | -0.24% | -25.44% |
| Uptrend pullback | 188 | 38% | -0.22% | -41.34% |

Score 3/3 signals: 15 closed, average +0.08%. Too few to mean anything.

**Plain reading:** these rules, as written, lost money over the past 30 days, mostly because 5m moves are small and the 0.2% round-trip fee eats them. The rules have not been tuned on purpose, so this number is honest. Do not trade them. Run the scanner on paper, let the journal collect 30+ live signals per setup, and change a rule only for a clear reason, then judge it on new live signals.

## Auto-improver (added 10 Dec 2026)

**Learns after every scan** from closed signals (most recent 50 per group, needs 20+ before acting):
- Blocks a setup on a coin, or a whole setup, when it is losing on average. Blocked signals are still recorded as "shadow" signals (not sent to you), so it can unblock them when they turn positive.
- Raises a setup's minimum score when low-score signals keep losing.
- Sends you a "Bot learned: ..." message for every change.

**Tunes weekly** (walk-forward): tries a small grid of setup settings on the past 45 days, then tests the best one on the newest 14 days it never saw. A change is kept only if it is also positive and better on those 14 days. It never touches risk per trade or fees.

First tune (10 Dec 2026): both proposed changes were rejected because they won on training data but lost on the newest 14 days. That is the improver protecting you from overfitting.

Commands: `--improver` (what it has learned), `--tune` (run the weekly tune now). State lives in `scanner_state.json`.

## Alerts in WAT
Every alert says "enter by" (10 minutes after the signal) and "sell by" (4 hours after) in WAT, and an EXIT message is sent when the target, stop or time limit is hit.
