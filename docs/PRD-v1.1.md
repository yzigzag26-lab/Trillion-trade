# Product Requirements Document (PRD) v1.1
## Trillion-trade — AI Crypto Scalping Signal Bot

**Date:** 9 December 2026  
**Status:** Active 72-hour MVP scope  
**Parent:** PRD v1.0 (long-term product vision)  
**Execution mode:** Dry-run / paper trading only

## 1. Executive summary

Trillion-trade is a crypto scalping analysis bot that delivers alerts and supported control commands through Freqtrade's built-in Telegram integration. The first 72-hour release uses Freqtrade rather than rebuilding market-data ingestion, backtesting, dry-run simulation and Telegram integration from scratch. It consumes Binance spot market data, evaluates a small set of free Freqtrade strategies, validates them against chronological historical data, combines eligible strategies into a regime-aware consensus strategy, and reports paper-trading signals and status through Telegram.

The MVP intentionally narrows the broader product vision. It does not attempt to deliver the complete adaptive, multi-exchange, spot-plus-futures platform in 72 hours.

## 2. Non-negotiable operating boundary

- Freqtrade must run with `dry_run: true`.
- No live orders, exchange trading permissions, withdrawal permissions or custody.
- Use public market data; do not add exchange API credentials unless strictly needed for read-only access.
- Telegram controls must be restricted to the project owner's Telegram user/chat ID.
- AI is an optional explanation layer only. It cannot calculate or modify entry, stop, target, stake size, risk, confidence or probability.
- All outputs are educational paper-trading simulations, not guarantees or personalized financial advice.

## 3. Product goals for the 72-hour MVP

1. Run Freqtrade successfully with Binance spot market data.
2. Monitor five specified USDT pairs.
3. Download and evaluate 180 days of historical candles.
4. Select up to three strategies using net-of-fee backtest results and validation checks.
5. Combine selected strategies in a regime-aware `ScalpConsensus` strategy.
6. Use dry-run wallet simulation with explicit paper-test risk controls.
7. Send signal and operational updates to Telegram.
8. Deploy the dry-run service with restart behavior and basic monitoring.
9. Produce reproducible backtest, holdout and smoke-test evidence.

## 4. Explicit MVP scope and decisions

| Topic | MVP decision |
|---|---|
| Exchange | Binance spot only |
| Data adapter | Freqtrade's exchange integration through CCXT |
| Pair list | BTC/USDT, ETH/USDT, SOL/USDT, BNB/USDT, XRP/USDT |
| Pair selection | Static list for v1; dynamic top-five ranking deferred |
| Main timeframe | 5m |
| Regime context | 15m primary regime filter plus 1h higher-timeframe context; detailed 1h confirmation rules must be specified and tested before implementation |
| 1m timeframe | Deferred; not used in v1 |
| Market type | Spot only |
| Futures | Deferred to v2; no futures signals in v1 |
| Runtime | Freqtrade, Docker preferred |
| Wallet | Virtual dry-run wallet; 1,000 USDT is the plan's example starting value |
| Open positions | Maximum 3 simultaneous paper positions |
| Per-trade risk | Target 1% of virtual wallet at stop, costs included |
| Daily loss stop | 3% of virtual-wallet equity; stop opening new paper positions after limit is reached |
| Strategies | Free Freqtrade strategy library; audit code before use |
| Selection | Choose up to 3 strategies after backtest and holdout validation |
| Regime filter | 15m EMA50/EMA200 and ADX |
| Consensus | At least 2 eligible strategies agree on same candle close |
| AI | Optional 1–2 line explanation from supplied facts only |
| Delivery | Freqtrade built-in Telegram integration |
| Deployment | Small non-US VPS per build brief; confirm provider, region and exchange access before deployment |

The 1% per-trade, 3 open-position and 3% daily-stop settings are **MVP paper-simulation parameters explicitly selected in the 72-hour plan**. They must be configurable, visibly documented and reviewed before extending the paper test. They are not recommendations for real-money trading. The owner has not selected a minimum confidence display threshold: show the calculated evidence/confidence information without inventing a cutoff.

## 5. Functional requirements

### FR-01 — Market data and history
- Connect to Binance spot through Freqtrade.
- Ingest the externally supplied Binance ZIP containing the requested 180 days of 5m, 15m and 1h data for the five configured pairs; validate its contents before use. Do not assume completeness from the archive description alone.
- Handle missing/incomplete candles and report archive-ingestion or data-download failures. The supplied archive is the historical-data source for the current research run; direct Binance downloads are not required to obtain that archive.
- Do not treat an unfinished candle as a confirmed candle-close signal.

### FR-02 — Strategy discovery and validation
- Import candidate strategies from the Freqtrade community strategy repository into the project's own strategy directory.
- Review source code and dependencies before running any imported strategy.
- Backtest candidates over the first 120 days; preserve the final 60 days as an untouched holdout.
- Rank candidates using net profit after fees, trade count, maximum drawdown and profit factor.
- Initial selection gates from the 72-hour brief: net profit above zero, at least 100 trades (lowered from 200 by owner decision, 10 Dec 2026), maximum drawdown below 15%, profit factor above 1.2.
- These are research selection gates for this MVP dataset, not claims of future performance.
- Run lookahead analysis on selected strategies. Drop strategies that fail.
- Hyperopt only stoploss and ROI parameters (300–500 epochs in the plan); do not optimize entry logic in v1.
- Re-test tuned strategies on the untouched 60-day holdout. Keep only strategies that remain net positive.

### FR-03 — ScalpConsensus
- Implement one combined strategy class named `ScalpConsensus`.
- Use 15m EMA50/EMA200 and ADX for the primary regime classification; use the supplied 1h candles as higher-timeframe regime context. Define and test the exact 1h confirmation rule before enabling it in strategy code.
- Trend strategies may vote only in the trend regime.
- Mean-reversion strategies may vote only in the range regime.
- ADX above 25 is the trend state; ADX below 20 is the range state; values from 20 through 25 are a no-trade transition zone.
- Require at least 2 eligible strategies to agree in the same direction on the same confirmed candle close.
- If consensus is absent, data is incomplete, or strategies conflict, return no entry.
- Backtest ScalpConsensus over the full 180 days and separately report holdout performance.

### FR-04 — Paper risk controls
- Set dry-run mode and a virtual wallet.
- Size positions through Freqtrade's custom stake sizing so the planned stop corresponds to approximately 1% virtual-wallet risk, including modeled fees.
- Maximum 3 simultaneous open paper trades.
- Configure the 3% daily loss stop and cooldown/protection behavior.
- Use Freqtrade protections such as StoplossGuard, MaxDrawdown and CooldownPeriod where compatible; document exact semantics and test them.
- Risk controls are deterministic and cannot be overridden by AI.
- If stop distance, stake size or costs cannot be calculated safely, do not open a simulated position.

### FR-05 — Telegram
- Use Freqtrade's built-in Telegram integration for alerts and supported control commands; do not build a separate custom Telegram delivery bot for the MVP.
- Restrict control commands to the owner's Telegram ID.
- Deliver signal messages showing pair, direction, entry, stop, target, paper risk %, regime, agreeing strategies, timeframe, and UTC plus WAT timestamps.
- Smoke-test `/status`, `/profit`, `/stop` and `/start`.
- Use Freqtrade's built-in notifications first; a small webhook listener is optional only if required to produce the agreed signal format.

### FR-06 — Optional AI explanation
- Optional FastAPI webhook receives an already-calculated signal payload.
- Send only validated signal facts to the chosen LLM provider (Groq is a candidate).
- Return a concise plain-English explanation, limited to the supplied facts.
- The explanation service must not create or alter numeric fields or signal direction.
- If the provider fails, the signal still publishes without an explanation.

### FR-07 — Deployment and monitoring
- Deploy using Docker Compose on a suitable non-US VPS as specified in the build brief; verify current Binance connectivity and provider terms before choosing.
- Configure restart policy `unless-stopped`.
- Keep Freqtrade API/UI bound to localhost or protected by an SSH tunnel; never expose an unauthenticated API publicly.
- Provide logs, health checks and a documented restart procedure.
- Confirm dry-run mode after deployment.

## 6. Signal message requirements

Every MVP signal must be explicitly labelled **PAPER / DRY-RUN** and include:
- Pair and direction.
- 5m timeframe and 15m regime context.
- Entry, stop-loss and take-profit.
- Risk as a percentage of virtual wallet under the configured simulation.
- Regime classification and the strategies that agreed.
- UTC generation time and WAT display time.
- Signal state and invalidation/exit updates when available.

Confidence should be described as evidence quality, not as a guaranteed win probability. A calibrated probability model is deferred to v2; do not fabricate a probability in v1.

## 7. Out of scope for the 72-hour MVP

- OKX cross-check or automatic failover (not part of the current Binance-only MVP).
- Dynamic top-five pair selection / VolumePairList.
- Futures market data or futures paper simulation.
- 1m and 3m signal timeframes.
- Automatic strategy-weight adaptation, champion/challenger promotion and FreqAI.
- Calibrated outcome probability.
- Custom multi-exchange market-data infrastructure and bespoke portfolio engine beyond what is needed for this MVP.
- Live execution of any kind.

## 8. Acceptance criteria

The 72-hour MVP is accepted only when evidence shows:
1. Freqtrade starts with Binance spot and `dry_run: true`.
2. All five configured pairs are recognized and data is available.
3. The supplied Binance archive is inspected and ingested; 180-day coverage and missing-data limitations are documented for every configured pair/timeframe.
4. Candidate strategies are backtested and a results table is saved.
5. Selected strategies pass lookahead analysis.
6. The final 60-day holdout remains net positive for each retained strategy and ScalpConsensus.
7. ScalpConsensus enforces regime eligibility and 2-of-N same-candle consensus.
8. Paper sizing, max open trades and daily loss protection are tested.
9. Telegram alerts arrive and command authorization is verified.
10. Optional AI failure does not block signal delivery and cannot alter signal facts.
11. Deployment restarts successfully and remains in dry-run.
12. No live-trading or withdrawal credentials exist in configuration.

## 9. Post-MVP roadmap

After the MVP is stable in paper mode, consider in this order: OKX independent data cross-check; dynamic top-five pair ranking; simulated futures; expanded 1m/3m/15m strategy support; calibrated probability; adaptive strategy weights with champion/challenger validation. Each requires a separate design and acceptance gate.

## 10. Relationship to PRD v1.0

PRD v1.0 remains the long-term product vision. This v1.1 document is the authoritative scope for the first 72-hour build and explicitly defers features that cannot responsibly be implemented and validated within that window.
