# Technical Architecture Document (TAD) v1.1
## Trillion-trade — Freqtrade-based 72-hour MVP

**Date:** 9 December 2026  
**Status:** Active implementation blueprint for the 72-hour MVP  
**Parent:** PRD v1.1; broader architecture in TAD v1.0  
**Runtime mode:** Dry-run only

## 1. Architecture summary

Use Freqtrade as the core application rather than recreating its exchange adapter, candle storage/download, backtesting, dry-run wallet, protections, Telegram integration and API/UI. Add only the project-specific strategy selection, regime filter, consensus, risk configuration, optional explanation webhook and deployment configuration needed for the 72-hour scope.

Start with one Freqtrade deployment and a small set of custom strategy/configuration files. Avoid introducing PostgreSQL, a separate market-data microservice, custom exchange WebSocket orchestration or an independent learning service in this MVP unless a demonstrated Freqtrade limitation requires it.

## 2. Runtime components

| Component | MVP implementation | Responsibility |
|---|---|---|
| Exchange adapter | Freqtrade / CCXT Binance connector | Binance spot candles and market access |
| Historical data | Supplied Binance ZIP, validated and ingested into Freqtrade's local data directory | Maintain 5m, 15m and 1h history; use direct Freqtrade downloads only for documented gaps or future refreshes |
| Strategy runtime | Freqtrade strategy interface | Run candidate strategies and ScalpConsensus |
| Backtest engine | Freqtrade backtesting | Cost-aware historical evaluation |
| Validation | lookahead-analysis, holdout backtest, optional recursive-analysis | Detect leakage and unstable indicator behavior |
| Parameter tuning | Freqtrade hyperopt | Stoploss and ROI only |
| Paper simulator | Freqtrade dry-run | Virtual wallet, simulated positions and lifecycle |
| Protections | Freqtrade protections | Stoploss guard, drawdown protection, cooldown |
| Notifications | Freqtrade Telegram | Alerts and owner commands |
| Optional explanation | FastAPI webhook + LLM provider | Explain supplied facts only |
| Runtime packaging | Docker / Docker Compose | Reproducible local and VPS runtime |

## 3. Repository layout

Recommended initial layout:

```text
Trillion-trade/
├── README.md
├── docs/
│   ├── PRD-v1.1.md
│   ├── TAD-v1.1.md
│   ├── 72-HOUR-PLAN.md
│   └── MILESTONES.md
├── user_data/
│   ├── config.json
│   ├── strategies/
│   │   └── ScalpConsensus.py
│   ├── data/                 # downloaded market data; normally gitignored
│   ├── backtest_results/     # reports; sanitize before committing
│   └── logs/                 # never commit secrets or private logs
├── explanation_service/      # optional; only if needed
│   ├── app.py
│   └── requirements.txt
├── docker-compose.yml
├── .env.example
├── .gitignore
└── tests/
    ├── test_regime_logic.py
    ├── test_consensus_logic.py
    └── test_risk_configuration.py
```

Do not commit downloaded candle databases, API tokens, Telegram bot tokens, private chat IDs, real credentials, or unreviewed third-party strategy code. Include a sanitized configuration template and setup instructions.

## 4. Exchange and pair configuration

- Exchange: Binance spot through Freqtrade's maintained CCXT integration.
- Fixed whitelist: BTC/USDT, ETH/USDT, SOL/USDT, BNB/USDT, XRP/USDT.
- Pair list: StaticPairList for the MVP.
- OKX is not connected in v1.1.
- No futures exchange type or futures endpoints.
- Never merge venue prices; this version has one venue only.
- Verify pair availability and exchange restrictions at setup time; if a pair is unavailable, report it and do not silently substitute a different pair.

## 5. Timeframes and candle integrity

- Main strategy timeframe: 5m.
- Informative context timeframe: 15m.
- The supplied archive includes 15m and 1h candles for regime evaluation. The defined primary regime classifier uses 15m EMA50/EMA200/ADX; 1h is the higher-timeframe regime context/confirmation input, but its exact confirmation rule must be specified and tested before implementation. The current ScalpConsensus file remains a no-entry placeholder.
- 1m and 3m are deferred.
- Evaluate strategy entries on confirmed candle close according to Freqtrade's strategy execution model.
- Record UTC timestamps in logs and reports. Render WAT (UTC+1) alongside UTC in Telegram.
- Do not use the phone's clock to decide candle closure.

## 6. Strategy research pipeline

1. Clone the Freqtrade community strategy repository into a temporary review location.
2. Inspect each candidate's source, dependencies, protections and external calls before copying it into `user_data/strategies`.
3. Run backtests on the first 120 days of the 180-day dataset.
4. Preserve the final 60 days as an untouched chronological holdout.
5. Rank by net results after configured fees, with trade count, drawdown and profit factor visible.
6. Retain the candidates meeting the PRD gates (owner decision 10 Dec 2026: up to five, min trades 100): net profit > 0, at least 100 trades, max drawdown < 15%, profit factor > 1.2.
7. Candidate priority lives in `user_data/strategies/candidates/candidate_registry.json`. When several eligible candidates signal on the same pair and candle, the entry is taken from the highest-priority one (research profit factor, ties by net profit). This does not replace the ScalpConsensus vote rule.
7. Run lookahead-analysis on each retained strategy; reject failures.
8. Hyperopt stoploss and ROI only, with 300–500 epochs as a time-boxed starting range.
9. Re-run each tuned strategy on the untouched 60-day holdout. Retain only those remaining net positive.
10. Store command lines, config snapshot, strategy commit/version, data range and reports for reproducibility.

If fewer than two independent eligible strategies survive, do not relax validation merely to force consensus. The MVP can report NO TRADE / insufficient validated strategies and document the blocker.

## 7. ScalpConsensus design

Implement a custom Freqtrade strategy class named `ScalpConsensus`.

### Regime filter
Use 15m EMA50, EMA200 and ADX:
- Trend regime: ADX > 25, with EMA relationship/direction used to establish trend direction.
- Range regime: ADX < 20.
- Transition/uncertain: ADX from 20 through 25 inclusive; no new entries.

The thresholds are the explicit MVP plan values. Make them named configuration constants so later tests can evaluate them; do not optimize them on the holdout set.

### Strategy eligibility
- Trend-following/momentum/breakout candidates can vote only when the trend regime and direction conditions are satisfied.
- Mean-reversion candidates can vote only in the range regime.
- A candidate strategy that failed validation, is disabled or has insufficient data cannot vote.
- Each strategy output must be aligned to the same pair and confirmed candle close.

### Consensus
- Require at least two eligible strategies to agree on direction at the same candle close.
- No agreement, conflicting direction, missing data or uncertain regime means no entry.
- Record which strategies voted and which were excluded, with reasons.
- Do not count multiple variants of the same underlying logic as independent votes without documenting their correlation.

## 8. Paper risk and protections

MVP paper configuration from the 72-hour plan:
- Virtual wallet example: 1,000 USDT.
- Approximate 1% of virtual-wallet equity at risk if the stop is reached, with fees included.
- Maximum 3 open paper trades.
- Daily loss stop: 3% of virtual-wallet equity.
- Freqtrade protections: StoplossGuard, MaxDrawdown and CooldownPeriod, configured and tested according to the installed Freqtrade version.

Implementation notes:
- Use `custom_stake_amount` or the appropriate current Freqtrade callback to derive stake from stop distance and modeled costs.
- Confirm the callback signature and semantics against the installed Freqtrade version before implementation.
- Do not assume a protection named “daily loss stop” has the exact required semantics; implement and test a dedicated daily equity-loss guard if built-in protections do not enforce the precise rule.
- Risk values are paper-simulation parameters, configurable and explicitly documented. They are not real-money recommendations.
- Fail closed if stop distance, pair precision, stake constraints or cost estimates make the sizing calculation invalid.

## 9. Backtesting and anti-overfit controls

- Fees must be configured in backtests and dry-run settings.
- Main selection period: first 120 days.
- Holdout: final 60 days, untouched during selection/tuning.
- Run lookahead-analysis for every retained strategy.
- Hyperopt only stoploss and ROI; do not tune entry logic in v1.
- Report net profit, trade count, max drawdown, profit factor and win rate.
- Run ScalpConsensus on the full 180-day range and report the holdout separately.
- Do not claim that a positive backtest proves future performance.
- After deployment, run 2–4 weeks of paper observation and compare dry-run outcomes with the backtest.

## 10. Telegram and optional AI explanation

### Telegram
Use Freqtrade's built-in Telegram module first. Set an explicit allowed chat/user ID list. Never expose control commands to untrusted users. Verify the exact command names and permissions for the installed version.

Signal fields: pair, direction, entry, stop, target, risk %, regime, agreeing strategies, timeframe, UTC timestamp and WAT timestamp. Mark every alert PAPER / DRY-RUN.

### Optional explanation webhook
Only add this if the basic signal delivery works first:
1. Freqtrade webhook sends a structured, already-calculated payload to FastAPI.
2. Validate schema and required facts.
3. Ask the LLM for a one- or two-line explanation constrained to those facts.
4. Validate response length and reject invented numeric claims.
5. If the LLM or webhook fails, the original Freqtrade alert still sends.

The LLM cannot set signal direction, price levels, size, risk, confidence or probability.

## 11. Deployment and security

- Docker Compose is the preferred deployment path.
- Use a VPS region suitable for reliable Binance connectivity and compliant with provider/exchange terms; the brief suggests a non-US region. Verify availability before paying for hosting.
- Restart policy: `unless-stopped`.
- Bind Freqtrade API/FreqUI to localhost or protect it with an SSH tunnel. Do not expose it publicly without strong authentication and network restrictions.
- Store secrets in environment variables or a server-side secret store; commit only `.env.example`.
- Telegram token must never appear in Git history.
- Do not create or store exchange trade/withdrawal keys.
- Add health checks, log rotation and documented restart steps.

## 12. Verification checklist

- [ ] `dry_run: true` verified in active config.
- [ ] Binance spot only; fixed five-pair whitelist.
- [ ] 5m main timeframe; 15m primary regime timeframe and 1h higher-timeframe regime context. The 1h confirmation rule remains to be specified and tested.
- [ ] Supplied Binance archive ingested and validated for 180-day coverage; first-120/final-60 chronological split preserved.
- [ ] Imported strategy code reviewed.
- [ ] Up to three selected strategies meet research gates.
- [ ] Lookahead analysis passes.
- [ ] Holdout results saved.
- [ ] ScalpConsensus enforces regime and 2-of-N logic.
- [ ] Risk sizing, max-open-trade and daily-stop behavior tested.
- [ ] Telegram allowlist tested.
- [ ] AI failure cannot block the signal or alter facts.
- [ ] API/UI not publicly exposed.
- [ ] No trading or withdrawal credentials.
- [ ] Restart after process/container interruption verified.

## 13. Deferred architecture from TAD v1.0

The following remain part of the long-term design, not the 72-hour implementation: optional OKX independent verification and controlled failover; dynamic top-five asset ranking; futures data and simulation; independent market-data pipeline; broad multi-timeframe strategy library; correlation-adjusted dynamic weighting; calibrated outcome probability; adaptive learning, champion/challenger and FreqAI; custom PostgreSQL event/audit architecture. Reintroduce each only through a versioned design and test plan.


## 14. Additive dual-intelligence architecture (post-MVP)

A separate design addendum, [Dual Intelligence Architecture Addendum](DUAL-INTELLIGENCE-ADDENDUM.md), records a Colt AI-inspired enhancement without replacing the current architecture.

The proposed future design adds two cooperating but distinct analytical responsibilities: Core A identifies candidate opportunities and records evidence; Core B independently validates regime, data quality, market conditions, and evidence reliability. The existing ScalpConsensus and deterministic risk engine retain final authority. Initially Core B is deterministic/rule-based; no second ML model is required.

This is post-MVP design only. It does not alter M1-M9, the active 72-hour plan, the Binance/CCXT adapter, Freqtrade, configured pairs/timeframes, or dry-run safety. The current ScalpConsensus placeholder remains fail-closed. See the addendum for boundaries, evaluation stages, and future acceptance criteria.
