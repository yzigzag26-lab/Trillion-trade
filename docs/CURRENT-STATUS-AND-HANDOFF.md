# Trillion-trade — Current Status and Build Handoff

**Updated:** 10 December 2026  
**Repository:** https://github.com/yzigzag26-lab/Trillion-trade  
**Purpose:** Single current handoff for every builder and reviewer. Read this file, `docs/M1-STATUS.md`, `docs/MILESTONES.md`, PRD v1.1 and TAD v1.1 before changing anything. GitHub is the shared source of truth; do not rely on old chat handoffs.

## Status after 10 December 2026 verification run

See [reports/2026-12-10-M1-M2-report.md](reports/2026-12-10-M1-M2-report.md).

- **M1:** PASS via Binance's official public-data endpoint (overlay `user_data/config.binance-public-data.json`); direct `api.binance.com` is HTTP 451 geo-restricted from the US test host. Pending: direct check on the owner's non-US VPS.
- **M2:** 15/15 datasets verified (0 gaps, 0 duplicates, aligned across timeframes) and read by Freqtrade. Pending: Supabase bucket cross-check (no access in this run).
- **Risk controls added (entries still disabled):** 1% risk sizing incl. fees via `custom_stake_amount`, stake cap 330 USDT, protections incl. 3% / 24h MaxDrawdown. Docker image pinned to 2026.9.
- **M3:** not started. Stop for review.

## One-line instruction

**Complete M1 and M2 only, document all work and evidence in this repository, and stop for independent review before starting M3.**

## Project state

MVP architecture: Freqtrade + CCXT + Binance Spot, public market data, dry-run only.

| Area | Current state | Remaining work |
|---|---|---|
| Core architecture | Defined | Preserve; no redesign. |
| Binance exchange choice | Confirmed for MVP | Do not switch to OKX/Kraken. |
| Freqtrade config | Previously passed six safety checks in Arena Debian 12 | Recheck current config/runtime. |
| Binance public connectivity | Failed in prior Arena environment after DNS; HTTPS/TLS reset before HTTP response | Diagnose and prove connectivity in intended environment. |
| Historical source archive | Inspected locally; reported 180-day dataset validated in preparation workflow | Verify stored objects against manifest/checksums. |
| Supabase Storage | Upload/extraction reported complete | Verify actual object list, sizes, checksums and readability. |
| Freqtrade historical-data integration | Not evidenced yet | Put verified Feather data into Freqtrade-compatible layout and run data checks. |
| M3 strategy research/backtesting | Not started | Do not start until M1 and M2 are signed off. |
| Telegram, optional AI, deployment | Later milestones | Do not start during this handoff. |

## Fixed design — do not change

- Binance Spot only for MVP; public endpoints only.
- No exchange account connection, API keys, private endpoints or credentials.
- Keep `dry_run: true` at all times.
- No live trading, live order execution, trading permissions or withdrawals.
- Pairs: BTC/USDT, ETH/USDT, SOL/USDT, BNB/USDT, XRP/USDT.
- Main timeframe: 5m. Context files: 15m and 1h.
- Preserve Freqtrade + CCXT, current PRD/TAD decisions, strategy design, risk settings and milestone order.
- Do not commit ZIPs, Feather data, credentials, tokens or private Supabase keys to Git.
- Never disable TLS verification to bypass a connection error.
- Do not introduce OKX/Kraken as a workaround.

## M1 — Binance connectivity and safe runtime

### Prior environment evidence

Previous Arena-managed Debian 12 environment reported Python 3.11.2, Freqtrade 2026.9, CCXT 4.5.97 and TA-Lib 0.8.4. Six configuration safety tests passed; JSON/Freqtrade config validation passed; ScalpConsensus was discoverable. Binance DNS resolution worked, but HTTPS/TLS was reset before an HTTP response. Ticker, candles and market metadata could not be retrieved; Freqtrade startup was blocked. These are historical results only.

First determine whether the old sandbox is available. If not, use a suitable temporary Debian/Linux cloud environment and record its identity and versions.

### Required tests

Run each layer independently and save commands, exit codes and sanitized logs:
1. DNS resolution of Binance API hostname.
2. HTTPS/TLS handshake with normal certificate verification.
3. Public `/api/v3/ping` and `/api/v3/time`.
4. Public BTC/USDT ticker.
5. Public historical klines/candles.
6. CCXT Binance market metadata / `load_markets()`.
7. Freqtrade market loading and startup using repository config.
8. Confirm all five pairs, spot market, 5m timeframe and active `dry_run: true`.
9. Rerun configuration safety tests on current branch.

If a test fails, classify the layer: DNS, routing/network policy, TLS, HTTP, endpoint, CCXT, Freqtrade or environment restrictions. A partial pass is not completion. Do not add API keys or disable TLS.

### M1 exit criteria

M1 passes only when Freqtrade retrieves Binance public market metadata and fresh public market data in the intended runtime, active config is confirmed safe, tests pass, and reproducible evidence is committed. A successful ping alone is insufficient.

## M2 — Supabase historical data and Freqtrade integration

### Data preparation history

The supplied Binance archive was previously inspected in the preparation workflow. It was reported to contain 15 Feather files (five pairs × three timeframes), UTC timestamps, aligned timeframes and regular intervals across the supplied 180-day window. A manifest and validation report were generated.

Pairs: BTC/USDT, ETH/USDT, SOL/USDT, BNB/USDT, XRP/USDT.  
Timeframes: 5m, 15m, 1h.

### Supabase destination and reported layout

Use only:
- Project: `trillion-trade-data`
- Project ref: `wrcgoakpzvgaccajrumk`
- Region: `eu-west-2`
- Private bucket: `trillion-market-data`

**Never use or modify the separate project `trillion-pa`.**

The latest ingestion operation was reported as uploading 19 objects:
- 15 individual Feather files under `historical/extracted/binance/`
- Original ZIP at `historical/original/binance-180d-all-pairs.zip`
- Manifest and validation report
- Prepared upload bundle retained as a master copy

Treat this as reported state until you independently enumerate the bucket and verify it. Do not assume objects are readable or correct solely because upload was reported successful. Do not make the bucket public. Never expose service-role keys or put secrets in Git.

### Required M2 tasks

1. Enumerate actual private-bucket object paths, sizes and metadata.
2. Read/download archive and Feather objects through an authorized secure workflow; verify SHA-256 against manifest where available.
3. Confirm exactly 15 expected datasets: five pairs × three timeframes.
4. Verify schema, UTC timestamps, ordering, duplicates, missing intervals, OHLCV validity, exact coverage and timeframe alignment.
5. Preserve chronological split: first 120 days research, final 60 days untouched holdout. Do not tune on holdout.
6. Convert/copy validated data into Freqtrade's expected local layout and run version-appropriate data checks.
7. Document gaps, conversion steps and any access limitations.
8. Keep data private and out of Git; retain master ZIP and validation artefacts in private Storage.

### M2 exit criteria

M2 passes when all 15 files are independently verified against manifest/expected coverage, integrity/timeframe checks pass (or exceptions are explicitly documented), and Freqtrade can read the historical data in its expected layout. Commit validation report, checksum evidence and exact commands/results to the repository. Storage object presence alone is not sufficient.

## Required repository deliverables

- Update `docs/M1-STATUS.md` with actual M1 results, environment/version details, reproducible commands, sanitized logs and pass/blocker status.
- Update this handoff with final M1/M2 status and blockers.
- Update `docs/MILESTONES.md` only when evidence supports status changes.
- Add a dated report under `docs/reports/` with M1/M2 evidence.
- Update README if its status summary becomes stale.
- Provide concise change summary and exact commit/PR links.

## Scope and stop condition

Do not start M3 strategy audit/backtesting, hyperopt, Telegram, optional LLM explanation or deployment. Do not change architecture or weaken validation. If Binance connectivity cannot be established, document the exact blocker, leave M1 open, and complete only M2 work that can safely proceed offline.

When M1 and M2 are complete, stop for independent review. GitHub is the source of truth; document all results here so the reviewer does not need a chat handoff or repeated manual repository sharing.
