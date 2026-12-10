# Trillion-trade — Milestones

This is the execution checklist for the first 72-hour MVP. Do not mark a milestone complete merely because code exists; its verification evidence must also exist. Owner-confirmed status: M1 and M2 complete; M3 complete; M4 complete (0 of 5 candidates retained); M5 complete (fail-closed, NO TRADE until candidates validate).

**Direction change 10 Dec 2026 (owner decision):** the full M6–M9 build is parked. The project now follows the lighter **signal-only scanner track (S1–S4)** below. The scanner only sends alerts; the owner decides every trade. M1–M5 work is kept and reused (data checks, regime detector).

## Day 1 — Foundation and strategy research

### M1. Freqtrade environment, Binance connectivity and safe configuration
**Tasks:** Install/verify Freqtrade; create user directory; configure Binance Spot; set `dry_run: true`; configure virtual wallet, five fixed pairs, 5m timeframe and max three open paper positions. Verify public Binance DNS, TLS/HTTPS, ping/time, ticker, candles, CCXT market metadata and Freqtrade market loading in the intended runtime environment.

**Exit gate:** Freqtrade starts and loads Binance market data; the active configuration is reviewed and confirms Binance Spot, the five fixed pairs, 5m timeframe and dry-run mode; configuration/safety tests pass; reproducible sanitized evidence is saved. DNS or ping alone does not satisfy this gate.

**Status 10 Dec 2026:** complete per owner confirmation. Historical environment caveats remain in the M1/M2 report.

### M2. Historical market data
**Tasks:** Validate the externally supplied Binance archive (180 days, five configured pairs, 5m/15m/1h); preserve the private master archive in Supabase Storage; verify the extracted individual Feather objects, manifest and validation report; check integrity, pair/timeframe coverage, UTC timestamps, duplicates, missing candles, OHLCV validity and candle alignment; make the validated data available in Freqtrade's expected data layout.

**Exit gate:** All 15 pair/timeframe datasets are verified against the manifest/checksums and expected coverage; gaps or unavailable instruments are documented; Freqtrade can read the historical files in its expected layout. Keep the ZIP and extracted data out of Git. Owner-confirmed: Hark's market dataset matches the verified Supabase dataset, and the prepared data is available in Freqtrade's expected Feather layout.

**Status 10 Dec 2026:** complete per owner confirmation; owner verified the Hark dataset matches the Supabase dataset. See [report](reports/2026-12-10-M1-M2-report.md).

## Day 1 — Strategy research (after M1 and M2)

### M3. Candidate strategy audit and baseline backtests
**Tasks:** Review imported strategy source; backtest candidates on the first 120 days; rank by net-of-fee metrics.

**Exit gate:** Reproducible report includes strategy name/version, trade count, net result, drawdown, profit factor and win rate. Up to three candidates pass the research gates.

**Status 10 Dec 2026:** complete. Five candidates retained for M4. See [report](reports/2026-12-10-M3-report.md).

## Day 2 — Validation and combined decision logic

### M4. Strategy validation and limited tuning
**Tasks:** Lookahead-analysis and recursive-analysis for all five candidates; 300-epoch ROI/stoploss-only hyperopt on the research window; tuned research backtests; one-time untouched 60-day holdout evaluation; deterministic gate evaluation and registry re-ranking.

**Exit gate:** Candidate passes only if lookahead is clean, holdout net profit > 0, holdout profit factor > 1.1 and holdout max drawdown < 15%. Fewer than 30 holdout trades is labelled low confidence, not an automatic failure. Zero survivors means no-signal research mode; never weaken gates.

**Status 10 Dec 2026:** complete. 0 of 5 candidates retained (all failed holdout after a research-window bull run and holdout drop). Holdout is now spent. See [M4 report](reports/2026-12-10-M4-report.md).

### M5. Regime detector and ScalpConsensus
**Tasks:** Implement 15m EMA50/EMA200 and ADX states; apply regime-specific strategy eligibility; require at least 2 eligible votes on the same candle close.

**Exit gate:** Unit tests cover trend, range, transition zone, conflicting votes, missing data and insufficient eligible strategies. All non-consensus cases produce no entry.

**Status 10 Dec 2026:** complete. 37/37 tests pass. System stays NO TRADE because M4 retained 0 candidates. 1h confirmation rule still unspecified. See [report](reports/2026-12-10-M5-report.md).

## Signal-only scanner track (active from 10 Dec 2026)

### S1. Build the scanner
**Tasks:** Public live candles; 15m regime check (M5 code); two long-only setups (uptrend pullback, range bounce); score 0–3; Telegram/console alert with entry, stop, target and 1% risk sizing; SQLite journal that marks each signal win/loss/expired after 0.2% fees; `--replay` sanity check.

**Exit gate:** Tests pass; one live scan runs cleanly; first replay result recorded honestly.

**Status 10 Dec 2026:** built in PR #13 (awaiting owner merge). 45/45 tests pass. 30-day replay negative after fees for both setups. See [scanner doc](SCANNER.md).

### S2. Paper journal (2–4 weeks)
**Tasks:** Run the scanner continuously (VPS or PC) with Telegram on; no rule changes; no real money.

**Exit gate:** At least 30 closed live signals per setup, or 4 weeks, whichever comes first.

### S3. Review and adjust
**Tasks:** Read `--report`; switch off any setup still losing after 30+ signals; change a rule only for a written reason, then judge it on new live signals only.

**Exit gate:** A written review with per-setup win rate and average result after fees.

### S4. Optional small manual trades
**Tasks:** Only if a setup is positive after fees on live paper signals. Owner places trades by hand, smallest size, 1% risk rule.

**Exit gate:** Owner's decision. No automated order placement is part of this track.

## Parked (from 10 Dec 2026)

M6–M9 below are parked, not cancelled. They can return if validated strategies exist later.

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

_Original plan, now parked:_ the 72-hour MVP is complete when M1–M7 and M9 pass. M8 is optional. If validation does not produce enough eligible strategies, report the limitation honestly and keep the system in no-signal/research mode rather than weakening the gates.

## v2 milestones (not part of the 72-hour deadline)

1. Binance + OKX independent data validation and controlled failover.
2. Dynamic top-five asset selection.
3. Spot plus simulated futures market coverage.
4. Broader multi-timeframe and multi-strategy framework.
5. Calibrated probability and uncertainty reporting.
6. Adaptive strategy weights, shadow comparison and champion/challenger rollback.
7. Expanded risk aggregation and portfolio-level analytics.
8. Extended paper-trading validation and operational hardening.
