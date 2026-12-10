# Trillion-trade — Dual Intelligence Architecture Addendum

**Version:** 1.0  
**Date:** 9 December 2026  
**Status:** Approved architectural direction for a post-MVP enhancement; not an implementation or milestone change  
**Reference studied:** Public descriptions of Colt AI / Bitcoin Intelligence Engine  
**Authority:** This addendum supplements TAD v1.1. It does not replace the PRD, TAD, active 72-hour plan, or milestone acceptance gates.

## 1. Purpose

Capture the useful architectural lessons from studying Colt AI while preserving Trillion-trade's existing Freqtrade-based architecture.

The useful idea is to separate opportunity discovery from independent context/quality validation. A system should not treat a directional prediction as sufficient reason to emit a signal. A separate validator should challenge the opportunity using market regime, data quality, liquidity, volatility, costs, and evidence reliability.

Colt's public material describes a dual-core approach and a large signal set. Its exact implementation, model types, signal definitions, training process, and performance have not been independently verified. Trillion-trade will adopt the architectural principle, not copy unverified implementation or performance claims.

## 2. Compatibility and scope protection

The following remain unchanged:

- Freqtrade remains the application, strategy, backtesting, and dry-run simulation foundation.
- CCXT remains the exchange adapter.
- Binance spot remains the MVP venue. The externally supplied historical archive removes the need for Arena to download the historical window itself, but it does not prove runtime connectivity to Binance's public API; fresh market data will still require a reachable Binance endpoint.
- The five fixed pairs remain BTC/USDT, ETH/USDT, SOL/USDT, BNB/USDT, XRP/USDT.
- 5m remains the primary strategy timeframe; 15m provides primary regime classification and 1h provides higher-timeframe regime context. The precise 1h confirmation rule must be specified and tested before implementation.
- The existing candidate-strategy audit, 120-day selection / 60-day untouched holdout, lookahead-analysis, and stoploss/ROI-only tuning gates remain unchanged.
- ScalpConsensus remains the deterministic strategy-combination point.
- The independent deterministic risk controls remain authoritative.
- Freqtrade dry-run / paper simulation remains mandatory. No live execution, trading credentials, or withdrawal permissions.
- Telegram delivery and the optional explanation layer retain their existing roles.

This design is additive and post-MVP. It does not add work to M1-M9, reorder milestones, weaken exit gates, or block completion of the existing 72-hour plan. The current ScalpConsensus placeholder remains fail-closed and must not be changed as part of this documentation update.

## 3. Proposed dual-intelligence design

### Intelligence Core A — Opportunity Analysis

**Question:** What possible market opportunity is present?

Responsibilities:
- Consume the same validated OHLCV and market context already available to Freqtrade.
- Organize evidence into categories rather than treating every indicator as an independent vote.
- Identify candidate direction and setup type using validated strategy outputs and documented features.
- Produce an auditable evidence record: pair, candle timestamp, candidate direction, setup category, supporting observations, opposing observations, and missing inputs.
- Avoid claiming a probability unless a separately validated calibration process exists.

Initial implementation should reuse the existing Freqtrade strategy library and strategy outputs. Do not introduce a second predictive ML model in the MVP.

### Intelligence Core B — Independent Context and Quality Validator

**Question:** Are the conditions sufficiently reliable for the candidate to proceed?

Responsibilities:
- Check market regime and whether the candidate setup is suitable for that regime.
- Check candle completeness, timestamp alignment, stale data, and missing inputs.
- Assess liquidity, spread, volatility, and estimated transaction costs where data is available.
- Identify correlated or duplicate evidence so several similar indicators are not mistaken for independent confirmation.
- Evaluate disagreement, uncertainty, and insufficient evidence.
- Return a structured result: PASS, REJECT, or INSUFFICIENT_DATA, with reason codes.

This core should initially be a deterministic analytical/rule-based component independent of Core A's directional conclusion. It is not an LLM and does not need a second ML model. A future ML validator may be evaluated only after there is enough labelled, leakage-controlled data to test it.

## 4. Decision flow and authority

The intended post-MVP flow is:

1. **Market data adapter:** Freqtrade/CCXT supplies venue-specific candles and market metadata.
2. **Data integrity checks:** reject stale, incomplete, misaligned, or unavailable inputs.
3. **Core A — Opportunity Analysis:** produces a candidate and evidence record.
4. **Core B — Context/Quality Validation:** independently passes, rejects, or abstains, with reason codes.
5. **Existing ScalpConsensus:** continues to enforce validated-strategy eligibility, regime rules, and same-candle agreement. The new cores do not bypass it.
6. **Existing deterministic Risk Engine:** checks stop validity, modeled costs, paper sizing, open-position limits, and daily simulation loss controls. It retains final veto authority.
7. **Freqtrade dry-run:** simulates only approved paper entries and position lifecycle.
8. **Explanation/Telegram:** explains the recorded facts and result. An LLM may summarize; it cannot change any decision or numeric field.

A candidate can proceed only when all required gates pass. Any conflict, validator rejection, missing data, or uncertainty requiring unavailable evidence results in NO TRADE / abstention. The validator cannot force a trade, and the explanation model cannot override any gate.

## 5. Evidence taxonomy

Group evidence into distinct families to reduce double-counting:

- **Trend and structure:** moving-average relationships, swing structure, trend persistence.
- **Momentum:** rate-of-change and momentum oscillators.
- **Volume and participation:** volume relative to baseline and available volume-derived features.
- **Volatility and range:** ATR, realized volatility, compression/expansion.
- **Breakout and retest:** range boundaries, confirmed breaks, retest behaviour.
- **Mean reversion:** deviation from a reference value and evidence of range conditions.
- **Market quality:** spread, liquidity, market availability, and estimated costs where supported.
- **Data integrity:** candle closure, freshness, timestamp alignment, missing values.

These are evidence categories, not a commitment to a fixed number of indicators or signals. Each feature must have a documented definition, timeframe, source, and test. Avoid adding redundant indicators merely to increase a signal count.

## 6. Independence and disagreement

- Core B must evaluate the candidate using explicit context and quality rules, not simply repeat Core A's score.
- Track which evidence families support or oppose a candidate.
- Correlated indicators or strategy variants must not count as independent votes without documented justification.
- Preserve disagreement and abstention as valid outcomes.
- Log decision reason codes so later analysis can determine whether a veto improved paper outcomes.
- Do not use agreement between two components as proof of accuracy.

## 7. Learning and evaluation — future only

After the MVP and an adequate forward paper-observation period, evaluate the two cores separately and together.

Required evaluation:
- Freeze the dataset and document chronological train, validation, and untouched test windows.
- Prevent lookahead, label leakage, and use of unfinished candles.
- Compare Core A alone, Core B as a filter, and the combined pipeline.
- Measure net-of-fee paper outcomes, trade count, drawdown, false-positive reduction, missed opportunities, abstention rate, and calibration where applicable.
- Include sample size and uncertainty; do not present raw confidence scores as win probabilities.
- Use shadow evaluation before changing any live paper decision path.
- Keep deterministic risk limits outside the learning loop.
- Any adaptive weights or model updates require bounded changes, minimum sample sizes, out-of-sample validation, versioning, and rollback.

No model training, automated weight adaptation, champion/challenger promotion, or FreqAI dependency is introduced by this addendum.

## 8. Implementation sequence

This is a proposed future enhancement sequence, not a change to the active milestone list:

- **After current MVP acceptance:** complete the existing 2–4 week paper-observation period and establish a baseline.
- **Design stage:** define feature contracts, evidence records, validator reason codes, and tests.
- **Shadow stage:** calculate Core A/Core B outputs alongside the existing system without affecting paper entries.
- **Evaluation stage:** compare shadow decisions against baseline with chronological out-of-sample evaluation.
- **Controlled integration stage:** only if evidence supports improvement, place the validator as an additional gate before the existing ScalpConsensus/risk path. Preserve every existing veto.
- **Review stage:** document results and approve a separately versioned milestone before implementation.

## 9. Acceptance criteria for a future implementation

- Existing MVP configuration, strategy behaviour, milestone gates, and dry-run safety remain intact.
- Core A outputs structured, reproducible evidence tied to a confirmed candle.
- Core B can independently PASS, REJECT, or abstain with explicit reason codes.
- Missing/stale data and unresolved disagreement fail closed.
- Correlated evidence is not double-counted.
- Core B cannot override ScalpConsensus or the deterministic risk engine.
- LLM explanation failure or hallucination cannot change or block the underlying decision.
- Shadow evaluation demonstrates measurable value against the existing baseline before integration.
- Tests cover disagreement, missing data, stale data, regime mismatch, correlated evidence, and validator failure.
- All evaluation results include data windows, sample size, fees/cost assumptions, and reproducible artifacts.

## 10. Explicit non-goals

- Replacing Freqtrade or CCXT.
- Changing the current exchange, pairs, timeframe, spot-only MVP, or dry-run mode.
- Replacing ScalpConsensus.
- Rewriting the existing milestones or the 72-hour build plan.
- Adding two expensive AI/ML models simply to imitate a public product description.
- Introducing a new database, message broker, microservice fleet, or custom market-data platform without a demonstrated need.
- Treating Colt AI's public claims as verified facts.
- Enabling live trading or real-money execution.
