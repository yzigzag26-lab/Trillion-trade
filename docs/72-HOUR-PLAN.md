# Trillion-trade — 72-Hour Build Plan

**Baseline date:** 9 December 2026  
**Objective:** Deliver a working Binance spot paper-trading scalping bot within 72 hours using Freqtrade, with alerts delivered through Freqtrade's built-in Telegram integration.  
**Hard boundary:** `dry_run: true`; no live orders or exchange trade/withdrawal permissions.

## Day 1 — Hours 0–24: Setup, data and strategy research

**Goal:** Freqtrade installed, the supplied 180-day Binance dataset ingested and validated, and up to three candidate strategies selected by net-of-fee backtest.

### Tasks
1. Install Freqtrade using Docker (preferred) or the supported Python installation method.
2. Create the Freqtrade user directory and generate a fresh configuration.
3. Configure Binance spot, USDT stake currency, dry-run mode, example 1,000 USDT virtual wallet, 5m main timeframe and maximum 3 open paper trades.
4. Configure the fixed whitelist: BTC/USDT, ETH/USDT, SOL/USDT, BNB/USDT and XRP/USDT.
5. Clone the Freqtrade community strategy repository into a review area; inspect code before copying candidate files.
6. Obtain the supplied Binance ZIP and inspect its archive structure; ingest 180 days of 5m, 15m and 1h data into Freqtrade's expected local data directory. Do not repeat the historical download from Arena unless validation identifies missing data.
7. Backtest candidate strategies on the first 120 days only. Keep the last 60 days untouched.
8. Rank candidates using net profit after fees, trade count, maximum drawdown and profit factor.
9. Save a results table: strategy, trade count, net return, max drawdown, profit factor and win rate.

### Initial research gates
- Net profit above zero after fees.
- At least 200 trades in the selection period.
- Maximum drawdown below 15%.
- Profit factor above 1.2.

These are selection gates for this historical research run, not performance guarantees. If too few strategies pass, record the result; do not quietly weaken the gates.

**Day 1 deliverable:** Validated and ingested Binance dataset, running Freqtrade configuration, candidate strategy audit notes and ranked backtest report.

## Day 2 — Hours 24–48: Validation and ScalpConsensus

**Goal:** Validate the selected strategies against leakage/overfit and implement the PRD's MVP regime, consensus and risk rules.

### Tasks
1. Run Freqtrade lookahead-analysis on each selected strategy. Drop any that fail.
2. Run recursive-analysis where indicator stability warrants it.
3. Hyperopt stoploss and ROI only, using a time-boxed 300–500 epoch run. Do not optimize entry logic in v1.
4. Backtest tuned strategies on the untouched final 60 days. Keep only those remaining net positive.
5. Implement `ScalpConsensus`:
   - Use 15m EMA50, EMA200 and ADX for regime context.
   - ADX > 25: trend regime.
   - ADX < 20: range regime.
   - ADX 20–25 inclusive: transition zone; no new entries.
   - Trend strategies vote only in the trend regime; mean-reversion strategies vote only in the range regime.
   - Require at least 2 eligible strategies to agree on the same confirmed candle close.
   - Otherwise return no entry / NO TRADE.
6. Implement/test paper sizing targeting 1% virtual-wallet risk per trade, including modeled fees.
7. Configure maximum 3 open paper positions, 3% daily loss stop and cooldown/protection behavior.
8. Backtest ScalpConsensus on the full 180 days and report the final 60-day holdout separately.

**Day 2 deliverable:** ScalpConsensus strategy, regime/consensus tests, selected strategy versions, full-period and holdout reports, tested paper risk protections.

## Day 3 — Hours 48–72: Telegram, optional explanation and deployment

**Goal:** Bot runs in dry-run on a server and sends paper signals to the authorized Telegram chat.

### Tasks
1. Create a Telegram bot with BotFather and configure its token in Freqtrade's built-in Telegram integration; retrieve the owner chat/user ID. This is Freqtrade's Telegram interface, not a separate custom bot implementation.
2. Enable Freqtrade's built-in Telegram integration and restrict controls to the owner ID.
3. Format alerts to include pair, direction, entry, stop, target, risk %, regime, agreeing strategies, and UTC/WAT timestamps.
4. Smoke-test `/status`, `/profit`, `/stop` and `/start` for the installed Freqtrade version.
5. Optional: connect a FastAPI webhook to an LLM provider for a one- or two-line explanation. It receives facts only; it cannot change numeric fields. Signal delivery must work if the AI provider is down.
6. Deploy with Docker Compose to a suitable VPS after verifying provider terms and Binance connectivity.
7. Set restart policy `unless-stopped`.
8. Keep Freqtrade API/FreqUI on localhost or behind an SSH tunnel.
9. Verify dry-run mode after deployment and perform a restart/smoke test.

**Day 3 deliverable:** Deployed dry-run bot, authorized Telegram alerts and commands, health/logging checks, and a completed acceptance checklist.

## 72-hour acceptance checklist

- [ ] Freqtrade starts and connects to Binance spot.
- [ ] Active configuration explicitly has `dry_run: true`.
- [ ] Fixed five-pair whitelist configured and verified.
- [ ] Supplied Binance archive validated and ingested for all five pairs and 5m/15m/1h timeframes; gaps or coverage limitations recorded.
- [ ] Candidate strategies backtested; top eligible strategies documented.
- [ ] Lookahead analysis passed for all retained strategies.
- [ ] Untouched 60-day holdout results saved.
- [ ] ScalpConsensus regime filter and 2-of-N same-candle consensus tested.
- [ ] Paper sizing, 3 open-position cap and daily loss stop tested.
- [ ] Telegram allowlist and required commands tested.
- [ ] Alerts show entry, stop, target, risk, regime, strategy agreement and UTC/WAT.
- [ ] Optional AI failure does not block alerts or change facts.
- [ ] VPS deployment restarts and remains dry-run.
- [ ] No live-trading or withdrawal keys are present.

## Important scope rule

If a task threatens the 72-hour deadline, preserve the safety and validation gates. Defer optional AI explanation or deployment polish before weakening holdout validation, risk controls, Telegram authorization or dry-run mode. A working but insufficiently validated strategy is not an accepted signal engine.

## After the 72 hours

Run paper mode for 2–4 weeks and compare forward dry-run results with backtests. The brief's proposed go-live criteria are retained only as a future review checklist; this project remains paper-trading only and does not implement live execution.

### v2 backlog
1. Optional OKX independent market-data cross-check (Binance remains the MVP source).
2. Dynamic top-five pair ranking (e.g. VolumePairList after evaluation).
3. Futures market data and futures dry-run simulation.
4. FreqAI or guarded adaptive strategy weights.
5. Calibrated outcome probability with sample-size and uncertainty reporting.
6. Broader strategy selection and portfolio intelligence from the original PRD/TAD.
