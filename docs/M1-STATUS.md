# M1 status — Binance connectivity and safe Freqtrade runtime

**Updated:** 10 December 2026  
**Source of truth:** this repository, especially this file and [CURRENT-STATUS-AND-HANDOFF.md](CURRENT-STATUS-AND-HANDOFF.md).  
**MVP architecture:** Binance Spot + Freqtrade/CCXT + public market data + dry-run only.

## Current position

M1 is **not complete**. The Freqtrade configuration and safety checks passed in a previous Arena Debian 12 environment, but Binance public API connectivity failed there and must be tested again in the intended build/runtime environment. Do not mark M1 complete based only on DNS resolution or a single successful HTTP request.

M2 historical data preparation has advanced substantially: the 180-day Binance archive was inspected locally, and the Supabase Storage upload/extraction operation was reported completed on 10 December 2026. See the M2 section in [CURRENT-STATUS-AND-HANDOFF.md](CURRENT-STATUS-AND-HANDOFF.md). The actual stored objects still need end-to-end verification and integration into Freqtrade before M2 is signed off.

## Fixed architecture and safety boundaries

- Binance Spot is the only MVP exchange/data venue. Do not switch to Kraken or OKX for this task.
- Public market-data endpoints only. No exchange account connection or API credentials are needed.
- Keep `dry_run: true` in the active configuration at all times.
- No live trading, live order execution, trading permissions, or withdrawal permissions.
- Keep the five fixed pairs: BTC/USDT, ETH/USDT, SOL/USDT, BNB/USDT, XRP/USDT.
- Main timeframe: 5m. Regime context: 15m and 1h.
- Do not change strategy logic, risk parameters, milestone order, or architecture merely to work around connectivity.
- Do not disable TLS verification, weaken security, or embed secrets in code, logs, GitHub, or prompts.

## Prior environment evidence (historical; must be reproduced)

The earlier Arena-managed Debian 12 sandbox reported:
- Python 3.11.2; Freqtrade 2026.9; CCXT 4.5.97; TA-Lib 0.8.4.
- Six configuration safety tests passed.
- JSON syntax and Freqtrade show-config passed.
- `ScalpConsensus` strategy was discoverable with status OK.
- DNS resolution for Binance succeeded.
- Binance HTTPS/TLS connections were reset before an HTTP response; ticker, candles, market metadata and dry-run startup were consequently blocked.
- Docker was unavailable in that sandbox.

These are historical results, not proof that the current environment behaves the same way.

## Required M1 work

Run tests from the actual intended Arena/cloud environment (or a newly provisioned equivalent if the old sandbox is unavailable). Record environment, date/time, commands, exit codes, and sanitized output.

1. Inspect the current repository, configuration and dependency pins before making changes.
2. Confirm DNS resolution for the Binance public API hostname.
3. Test HTTPS/TLS without bypassing certificate verification.
4. Test public endpoints:
   - `https://api.binance.com/api/v3/ping`
   - `https://api.binance.com/api/v3/time`
   - public BTC/USDT ticker
   - public historical klines/candles
5. Test CCXT Binance market metadata retrieval.
6. Test Freqtrade startup/market loading using the repository configuration.
7. Confirm the active runtime configuration is Binance Spot and `dry_run: true`; verify all five pairs and the intended 5m timeframe.
8. If any step fails, identify the failure layer (DNS, TLS, HTTP, endpoint, CCXT, Freqtrade, or environment policy). Do not silently switch exchange, disable TLS, or claim success from a partial test.
9. Make only necessary, minimal changes. Explain each change and provide a diff.
10. Save a reproducible M1 report and sanitized logs in the repository.

## M1 verification ledger

| Check | Current status | Evidence / next action |
|---|---|---|
| Binance is the sole MVP exchange | CONFIRMED DESIGN | No exchange change. |
| Five fixed pairs / 5m configuration | PASSED IN PRIOR ARENA SESSION | Recheck active runtime config. |
| `dry_run: true` | PASSED IN PRIOR ARENA SESSION | Reconfirm from active runtime config. |
| Six configuration safety tests | PASSED IN PRIOR ARENA SESSION | Rerun on current branch/environment. |
| Strategy discovery | PASSED IN PRIOR ARENA SESSION | Recheck if dependencies/config change. |
| Binance DNS | PASSED IN PRIOR ARENA SESSION | Retest and record. |
| Binance HTTPS/TLS | FAILED IN PRIOR ARENA SESSION | Diagnose in intended environment. |
| Binance ping/time/ticker/klines | BLOCKED IN PRIOR ARENA SESSION | Test each endpoint independently. |
| CCXT market metadata | FAILED/BLOCKED IN PRIOR ARENA SESSION | Must succeed. |
| Freqtrade market load/startup | NOT VERIFIED | Must succeed with dry-run config. |
| Intended runtime public API connectivity | NOT VERIFIED | Required exit evidence. |

## M1 exit gate

M1 may be marked complete only when:
- Freqtrade can reach Binance public market data from the intended runtime environment;
- CCXT market metadata and required market loading work;
- the active configuration is reviewed and confirms Binance Spot, the five fixed pairs, 5m and `dry_run: true`;
- configuration/safety tests pass;
- reproducible logs and a completion report are committed.

A successful ping alone is insufficient. No account credentials or private exchange endpoints are part of acceptance.

## Next

Complete M1 and M2 as a bounded handoff task, following [CURRENT-STATUS-AND-HANDOFF.md](CURRENT-STATUS-AND-HANDOFF.md). Do not begin M3 strategy research/backtesting until the M1 and M2 exit gates are evidenced and reviewed.
