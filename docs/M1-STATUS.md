# M1 implementation status — Binance data and safe configuration

**Updated:** 10 December 2026  
**Project source of truth:** Binance spot; Freqtrade/CCXT; dry-run only.

## Current data decision

Binance remains the sole exchange/data venue for the MVP. The OKX/Kraken alternative-provider investigation is no longer required for the current historical-data task.

Hark Pro has supplied a ZIP archive that is reported to contain:
- Five pairs: BTC/USDT, ETH/USDT, SOL/USDT, BNB/USDT and XRP/USDT.
- Three timeframes: 5m, 15m and 1h.
- A 180-day historical window.

**Important status distinction:** The archive has been reported as obtained, but its bytes have not yet been inspected by this repository or validated by Arena. Pair/timeframe coverage, exact date range, file format, UTC timestamps, duplicates, missing candles, candle alignment and data integrity remain **NOT VERIFIED** until the ZIP is made accessible to the build environment and checks are run.

The planned workflow is to retain a private persistent copy (Supabase Storage is the proposed destination, subject to project/bucket setup and storage-limit checks), then extract/convert the files into Freqtrade's expected local data layout. The dataset itself must not be committed to Git. The 15m and 1h files are intended for regime evaluation: 15m is the defined primary regime classifier, while the exact 1h higher-timeframe confirmation rule remains to be specified and tested before implementation.

## Existing M1 foundation

The following results were reported from the earlier Arena-managed Debian 12 sandbox and remain historical environment evidence, not proof of a currently running service:
- Python 3.11.2; Freqtrade 2026.9; CCXT 4.5.97; TA-Lib 0.8.4.
- Six configuration safety tests passed.
- JSON syntax and Freqtrade show-config passed.
- ScalpConsensus was discoverable with status OK.
- Docker was unavailable in that sandbox.
- The checked-in configuration uses Binance spot, the five fixed pairs, 5m timeframe and dry_run: true.

## Network-access distinction

The earlier Arena sandbox could resolve Binance DNS but its HTTPS/TLS connections to Binance's public API were reset before an HTTP response. That prevented Arena from downloading historical data directly and prevented market metadata retrieval in that sandbox.

The externally supplied ZIP can bypass the need for Arena to download the **historical research window** from Binance. It does **not** establish that the eventual running Freqtrade service can reach Binance for fresh market data. Runtime public-API connectivity must still be verified in the intended deployment environment before dry-run operation can be accepted.

No API credentials, account endpoints, live orders, trading permissions or withdrawal permissions are required or permitted for this project.

## Current verification ledger

| Item | Status | Notes |
|---|---|---|
| Binance remains MVP exchange | **CONFIRMED DESIGN** | No exchange migration. |
| Archive reportedly contains five pairs and 5m/15m/1h | **SUPPLIED — NOT VERIFIED** | Awaiting ZIP access and inspection. |
| 180-day coverage | **NOT VERIFIED** | Must inspect actual timestamps for each pair/timeframe. |
| Archive integrity and file format | **NOT VERIFIED** | Inspect ZIP and files before extraction. |
| UTC consistency, duplicates and missing candles | **NOT VERIFIED** | Required dataset checks. |
| Freqtrade configuration and strategy discovery | **PASSED IN PRIOR ARENA SESSION** | Historical result; rerun after integration if relevant. |
| Six config safety tests | **PASSED IN PRIOR ARENA SESSION** | Historical result; rerun on current branch. |
| Binance public API from prior Arena sandbox | **FAILED** | TLS connection reset before HTTP response. |
| Binance public API from intended runtime host | **NOT TESTED** | Required for fresh market data and runtime operation. |
| Historical dataset ingested into Freqtrade | **NOT TESTED** | Awaiting archive transfer and validation. |
| Backtesting and holdout evaluation | **NOT TESTED** | Must follow data validation. |
| Dry-run service running successfully | **NOT VERIFIED** | Prior startup was blocked by market metadata access. |
| Telegram runtime | **NOT TESTED** | Later milestone. |
| Supabase persistent copy | **PLANNED, NOT CONFIGURED** | Private bucket/project and access method still need setup. |

## Next actions

1. Make the ZIP available to the Arena build environment through the agreed private storage/transfer path.
2. Inspect archive listing and file formats before extraction.
3. Verify all five pairs and all three timeframes, including actual 180-day coverage.
4. Check UTC timestamps, duplicate rows, missing intervals, OHLCV validity and 5m/15m/1h alignment.
5. Preserve the chronological 120-day research / 60-day untouched holdout split.
6. Integrate validated files into Freqtrade's expected local data directory.
7. Run configuration/data checks, then strategy research and backtesting.
8. Separately verify fresh Binance public market-data connectivity from the intended runtime environment before claiming the dry-run service works.

## Safety and scope

- Keep dry_run: true at all times.
- Binance public market data only; no account connection or exchange credentials.
- No live trading, order execution, trading permissions or withdrawal permissions.
- Preserve the five-pair spot-only MVP, strategy validation gates, risk controls and milestone order.
- Do not mark dataset validation, backtesting, Telegram or runtime milestones complete without reproducible evidence.