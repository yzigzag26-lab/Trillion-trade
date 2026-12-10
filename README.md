# Trillion-trade

**AI Crypto Scalping Signal Bot — 72-hour paper-trading MVP**

Trillion-trade is a crypto market-analysis and paper-trading signal system delivered through Freqtrade's built-in Telegram integration (not a separate custom Telegram bot). The first build is deliberately narrow: Binance spot data, five fixed USDT pairs, a 5-minute strategy timeframe, 15-minute trend/regime context, Freqtrade, and dry-run only.

> **Safety boundary:** paper trading only. Keep `dry_run: true`. Do not configure exchange trading or withdrawal permissions. No live order execution is part of this project.

## Current work status

**Active task: complete M1 (Binance public connectivity and safe Freqtrade runtime) and M2 (historical dataset verification and Freqtrade integration). Do not start M3 until both are evidenced and independently reviewed.**

Latest evidence: [M1/M2 report, 10 Dec 2026](docs/reports/2026-12-10-M1-M2-report.md) — M1 passes on Binance's public-data endpoint (VPS direct check pending), M2 data verified (Supabase cross-check pending).

Read [Current Status and Build Handoff](docs/CURRENT-STATUS-AND-HANDOFF.md) first. It is the authoritative shared handoff for builders and reviewers.

## Documentation

- [Current status and build handoff](docs/CURRENT-STATUS-AND-HANDOFF.md)
- [M1 status — Binance connectivity and safe configuration](docs/M1-STATUS.md)
- [PRD v1.1 — 72-hour MVP product requirements](docs/PRD-v1.1.md)
- [TAD v1.1 — 72-hour MVP technical architecture](docs/TAD-v1.1.md)
- [Dual Intelligence Architecture Addendum — post-MVP enhancement](docs/DUAL-INTELLIGENCE-ADDENDUM.md)
- [72-hour implementation plan](docs/72-HOUR-PLAN.md)
- [Milestones and acceptance gates](docs/MILESTONES.md)
- [M1/M2 verification report — 10 Dec 2026](docs/reports/2026-12-10-M1-M2-report.md)

## Baseline decisions

| Area | 72-hour MVP |
|---|---|
| Framework | Freqtrade |
| Exchange/data | Binance spot via Freqtrade/CCXT; historical candles supplied as an external ZIP archive |
| Pairs | BTC/USDT, ETH/USDT, SOL/USDT, BNB/USDT, XRP/USDT |
| Main timeframe | 5m |
| Regime context | 15m primary + 1h higher-timeframe context (1h confirmation rules pending implementation) |
| Mode | Dry-run / paper wallet |
| Risk simulation | 1% virtual-wallet risk per trade; max 3 open paper trades; 3% daily loss stop |
| Strategy | Top 3 eligible free strategies after cost-aware validation, combined in ScalpConsensus |
| Consensus | At least 2 eligible strategies agree at candle close |
| AI | Optional short explanation only; never sets numeric signal fields |
| Delivery | Freqtrade built-in Telegram integration |
| Deferred | OKX cross-check, dynamic top-five selection, futures simulation, adaptive weights/FreqAI, calibrated probability |

The 1% / 3-trade / 3%-daily values are the explicit **72-hour paper-test configuration** from the build brief. They are not real-money recommendations or permanent product-wide defaults. Keep them configurable and review them before any later paper-test phase. Confidence is reported as evidence quality; no arbitrary minimum confidence filter is introduced in this MVP.

## Repository status

The 72-hour plan is the active MVP scope. The broader PRD/TAD v1.0 vision is retained as the long-term product direction, while these v1.1 documents define the MVP. A Binance historical-data archive has been supplied externally and is awaiting ingestion and validation; this does not yet prove the archive is complete or make Binance's public API reachable from the runtime environment. The dual-intelligence addendum is an additive post-MVP design reference only; it does not change current milestones or implementation gates.
