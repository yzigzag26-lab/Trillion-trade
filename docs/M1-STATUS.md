# M1 status — Binance connectivity and safe Freqtrade runtime

**Updated:** 10 December 2026 (verification run)  
**Source of truth:** this repository, especially this file and [CURRENT-STATUS-AND-HANDOFF.md](CURRENT-STATUS-AND-HANDOFF.md).  
**MVP architecture:** Binance Spot + Freqtrade/CCXT + public market data + dry-run only.

## Current position

**10 December 2026 run — see [reports/2026-12-10-M1-M2-report.md](reports/2026-12-10-M1-M2-report.md).** M1 **passes on Binance's official public-data endpoint** (`data-api.binance.vision`): Freqtrade 2026.9 loads Binance Spot metadata, the five pairs and fresh 5m candles in dry-run, and 11/11 safety tests pass. Direct `api.binance.com` returns **HTTP 451 (geo-restricted location)** from the US-region test host; DNS and TLS pass, so the failure layer is network policy, not TLS. **Remaining sign-off:** repeat the direct check on the owner's non-US VPS (commands in the report).

M2 data is verified and readable by Freqtrade (15/15 datasets, 0 gaps). The Supabase Storage cross-check is still open because the bucket was not accessible to this run.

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

| Check | Status (10 Dec 2026) | Evidence / next action |
|---|---|---|
| Binance is the sole MVP exchange | CONFIRMED DESIGN | No exchange change. |
| Five fixed pairs / 5m configuration | PASS | m1-04 startup log, `show-config`. |
| `dry_run: true` | PASS | "Dry run is enabled" in m1-04. |
| Configuration safety tests | PASS (11/11) | 6 original + 5 risk-control tests. |
| Strategy discovery | PASS | `list-strategies`: ScalpConsensus OK. |
| Binance DNS | PASS | m1-01. |
| Binance HTTPS/TLS | PASS (verify code 0) | m1-01. |
| `api.binance.com` ping/time/ticker/klines | BLOCKED — HTTP 451 geo-restriction on US host | Recheck on non-US VPS. |
| Binance public-data host ping/time/ticker/klines | PASS | m1-01. |
| CCXT market metadata | PASS via public-data host (3,766 spot markets) | m1-03. |
| Freqtrade market load/startup | PASS via public-data overlay (RUNNING, candles refreshed) | m1-04. |
| Intended runtime (owner VPS) direct connectivity | PENDING | Owner runs 3 commands in report. |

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
