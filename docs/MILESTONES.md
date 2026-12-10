# Trillion-trade — Milestones

This is the execution checklist for the first 72-hour MVP. Do not mark a milestone complete merely because code exists; its verification evidence must also exist. The current work order is to finish M1 and M2 before starting M3.

## Day 1 — Foundation and strategy research

### M1. Freqtrade environment, Binance connectivity and safe configuration
**Tasks:** Install/verify Freqtrade; create user directory; configure Binance Spot; set `dry_run: true`; configure virtual wallet, five fixed pairs, 5m timeframe and max three open paper positions. Verify public Binance DNS, TLS/HTTPS, ping/time, ticker, candles, CCXT market metadata and Freqtrade market loading in the intended runtime environment.

**Exit gate:** Freqtrade starts and loads Binance market data; the active configuration is reviewed and confirms Binance Spot, the five fixed pairs, 5m timeframe and dry-run mode; configuration/safety tests pass; reproducible sanitized evidence is saved. DNS or ping alone does not satisfy this gate.

**Status 10 Dec 2026:** passed on Binance's public-data endpoint; direct check on the owner's non-US VPS pending. See [report](reports/2026-12-10-M1-M2-report.md).

### M2. Historical market data
**Tasks:** Validate the externally supplied Binance archive (180 days, five configured pairs, 5m/15m/1h); preserve the private master archive in Supabase Storage; verify the extracted individual Feather objects, manifest and validation report; check integrity, pair/timeframe coverage, UTC timestamps, duplicates, missing candles, OHLCV validity and candle alignment; make the validated data available in Freqtrade's expected data layout.

**Exit gate:** All 15 pair/timeframe datasets are verified against the manifest/checksums and expected coverage; gaps or unavailable instruments are documented; Freqtrade can read the historical files in its expected layout. Keep the ZIP and extracted data out of Git. The archive was already inspected locally, but the Supabase objects and Freqtrade integration still require end-to-end confirmation.

**Status 10 Dec 2026:** 15/15 datasets verified and readable by Freqtrade (Binance official archive). Supabase bucket cross-check pending. See [report](reports/2026-12-10-M1-M2-report.md).

## Day 1 — Strategy research (after M1 and M2)

### M3. Candidate strategy audit and baseline backtests
**Tasks:** Review imported strategy source; backtest candidates on the first 120 days; rank by net-of-fee metrics.

**Exit gate:** Reproducible report includes strategy name/version, trade count, net result, drawdown, profit factor and win rate. Up to three candidates pass the research gates.

**Status 10 Dec 2026:** baseline backtests done for 37 community candidates; 5 candidates retained after the owner lowered the trade gate to 100 (priority in `candidate_registry.json`). See [report](reports/2026-12-10-M3-report.md).

## Day 2 — Validation and combined decision logic

### M4. Strategy validation and limited tuning
**Tasks:** Lookahead-analysis; recursive-analysis where appropriate; stoploss/ROI-only hyperopt; untouched 60-day holdout evaluation.

**Exit gate:** Retained strategies pass lookahead analysis and remain net positive on the untouched holdout. Failed candidates are excluded.

### M5. Regime detector and ScalpConsensus
**Tasks:** Implement 15m EMA50/EMA200 and ADX states; apply regime-specific strategy eligibility; require at least 2 eligible votes on the same candle close.

**Exit gate:** Unit tests cover trend, range, transition zone, conflicting votes, missing data and insufficient eligible strategies. All non-consensus cases produce no entry.

### M6. Paper risk controls and integrated backtest
**Tasks:** Implement stop-based sizing targeting 1% virtual equity risk including fees; cap at 3 open positions; enforce 3% daily loss stop; test cooldown/protection behavior; backtest ScalpConsensus on 180 days and report holdout separately.

**Exit gate:** Risk calculations and circuit breakers pass tests; full-period and holdout results are saved. No risk parameter is treated as a real-money recommendation.

## Day 3 — Telegram and deployment

### M7. Telegram delivery and authorization
**Tasks:** Configure Freqtrade's built-in Telegram integration (using a BotFather-created bot token); allowlist owner ID; format paper signal; smoke-test supported status, profit, stop and start commands. No separate custom Telegram bot is built for the MVP.

**Exit gate:** Authorized chat receives a test alert; unauthorized users cannot control the bot; all required fields and UTC/WAT times appear.

### M8. Optional AI explanation
**Tasks:** Only after core alerts work, add webhook + FastAPI + LLM explanation constrained to supplied signal facts.

**Exit gate:** AI cannot change pair, direction, entry, stop, target, risk or confidence; provider failure leaves core alert delivery operational. This milestone may be deferred without failing the MVP.

### M9. Deployment, health checks and final acceptance
**Tasks:** Deploy via Docker Compose; configure restart policy; protect API/FreqUI; verify dry-run after restart; complete acceptance checklist.

**Exit gate:** Service survives restart, logs/health are accessible to the owner, Telegram works, and active configuration remains dry-run.

## Overall MVP completion

The 72-hour MVP is complete when M1–M7 and M9 pass. M8 is optional. If validation does not produce enough eligible strategies, report the limitation honestly and keep the system in no-signal/research mode rather than weakening the gates.

## v2 milestones (not part of the 72-hour deadline)

1. Binance + OKX independent data validation and controlled failover.
2. Dynamic top-five asset selection.
3. Spot plus simulated futures market coverage.
4. Broader multi-timeframe and multi-strategy framework.
5. Calibrated probability and uncertainty reporting.
6. Adaptive strategy weights, shadow comparison and champion/challenger rollback.
7. Expanded risk aggregation and portfolio-level analytics.
8. Extended paper-trading validation and operational hardening.
