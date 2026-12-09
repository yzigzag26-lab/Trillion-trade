# M1 implementation status — environment and safe configuration

## Environment prepared

- Provider: Arena.ai-managed ephemeral Linux sandbox (not a dedicated cloud VM).
- OS: Debian GNU/Linux 12 (bookworm), x86_64.
- Python: 3.11.2.
- Freqtrade: 2026.9 (installed from PyPI using the official documented PyPI alternative); CCXT 4.5.97; TA-Lib 0.8.4.
- Git: 2.39.5.
- Docker: unavailable (`docker` command not installed).
- Resources observed: 3.8 GiB RAM, approximately 20 GiB free disk at start. No paid services or permanent servers were started.
- Installation used an isolated `.venv` and pinned package set in `requirements-m1.txt`. `.venv` is ignored and is not committed.

## Existing-project review and minimal corrections

- The PRD/TAD/milestone documents agree on Binance spot, the five fixed pairs, 5m main timeframe, 15m context timeframe, dry-run, and three concurrent paper positions. The existing `ScalpConsensus` is an intentional fail-closed placeholder and does not implement the later 15m regime/consensus logic yet.
- The pre-existing config included partial `telegram` and `api_server` objects. Freqtrade 2026.9 rejects these objects unless their credential/config fields are supplied, even with `enabled: false`. Those unused objects are now omitted so Telegram and API server remain at Freqtrade's disabled defaults and no dummy credentials/secrets are introduced.
- Passing the configured strategy directory again with `--strategy-path` caused Freqtrade to scan the default directory twice and report duplicate `ScalpConsensus` entries. The redundant option was removed from Compose; standard user-data discovery returns one strategy with status `OK`.
- Older M1 status text saying all outbound network was unavailable was no longer accurate for this sandbox: PyPI and GitHub were reachable, but Binance's public API endpoint was not.

## Verification results

| Check | Result | Evidence |
|---|---|---|
| Isolated Freqtrade installation | **PASSED** | Installed Freqtrade 2026.9, CCXT 4.5.97, TA-Lib 0.8.4 in `.venv`. |
| Config safety tests | **PASSED** | `python -m unittest discover -s tests -v` — 6 tests passed. |
| JSON syntax | **PASSED** | `python -m json.tool user_data/config.json`. |
| Freqtrade config validation | **PASSED** | `.venv/bin/freqtrade show-config --config user_data/config.json` exited successfully and showed `dry_run: true`, spot mode, five configured pairs, and max-open-trades 3. |
| Strategy discovery | **PASSED** | `.venv/bin/freqtrade list-strategies --config user_data/config.json` found `ScalpConsensus` with status `OK`, with no duplicate. |
| Binance DNS resolution (latest 2026-12-09 check) | **PASSED** | `getent ahosts api.binance.com` resolved `18.238.229.202`; not a DNS failure. |
| Public Binance HTTPS / ping (latest check) | **FAILED** | `curl` returned `curl: (35) OpenSSL SSL_connect: SSL_ERROR_SYSCALL`; CCXT returned `NetworkError` before receiving any HTTP response. |
| BTC/USDT public ticker (latest check) | **FAILED** | CCXT public `ticker/price?symbol=BTCUSDT` request returned `NetworkError`; no ticker value received. |
| BTC/USDT 5m OHLCV sample (latest check) | **FAILED** | CCXT public `klines?symbol=BTCUSDT&interval=5m&limit=3` request returned `NetworkError`; zero candles received. |
| Freqtrade Binance market metadata (latest check) | **FAILED** | `freqtrade list-markets --config user_data/config.json --base BTC --quote USDT` failed to load `/api/v3/exchangeInfo`, exit code 2 (`ConnectionResetError` / `ExchangeNotAvailable`). |
| Small historical candle download | **FAILED / no data saved** | Earlier one-day BTC/USDT 5m Freqtrade `download-data` attempt failed at market loading. The 180-day target was not attempted. |
| Dry-run trade startup | **BLOCKED / NOT TESTED in latest check** | This check skipped startup because its prerequisite—public Binance connectivity—failed. In an earlier session, startup entered `dry_run` mode and logged the 3-trade cap, then failed because Binance markets could not load. No orders were placed. |
| Docker image / Compose smoke test | **NOT TESTED** | Docker CLI/daemon is not available in this sandbox. |

The 2026-12-09 detailed endpoint probes and raw errors are recorded in [`CHATGPT-HANDOFF.md`](CHATGPT-HANDOFF.md). DNS resolves, while TLS connections are reset before an HTTP response; this is consistent with sandbox egress filtering rather than a DNS issue. No workaround was attempted. The checked-in config still has `dry_run: true`; the earlier dry-run attempt did not become a running service because exchange metadata could not load.

## Reproduce locally in Linux

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install --requirement requirements-m1.txt
.venv/bin/freqtrade show-config --config user_data/config.json
.venv/bin/freqtrade list-strategies --config user_data/config.json
.venv/bin/python -m unittest discover -s tests -v
```

For a network-enabled environment, validate public Binance access and dry-run startup only with:

```bash
.venv/bin/freqtrade download-data --config user_data/config.json --pairs BTC/USDT --timeframes 5m --days 1
.venv/bin/freqtrade trade --config user_data/config.json --strategy ScalpConsensus --dry-run
```

Do not add exchange keys or enable live trading. The API server and Telegram integration remain unconfigured and disabled. Keep any future Freqtrade API bound to loopback or otherwise protected; do not publish it.

## Remaining M1 blockers

1. Run the public-data download and dry-run startup in an environment with permitted Binance public API egress.
2. Run the Docker/Compose smoke test on a host with Docker if container startup is required.
3. Download and inspect the requested 180-day research dataset after access is available; no data coverage claims are made here.

No strategy, risk architecture, pair set, or market type was changed. `ScalpConsensus` intentionally produces no entry signals pending later research and strategy milestones.

## Public exchange market-data investigation — 2026-12-09

This addendum follows the existing Binance check and does not change the configured exchange. The pinned runtime was recreated in the ignored `.venv`: Python 3.11.2, Freqtrade 2026.9, CCXT 4.5.97. Requests used public unauthenticated endpoints only; no account or order APIs were called.

| Check | Result | Evidence |
|---|---|---|
| Freqtrade/CCXT runtime | **PASSED** | `.venv` installed successfully from `requirements-m1.txt`; Freqtrade reports 2026.9 and CCXT 4.5.97. |
| OKX and Kraken adapter capability | **PASSED** | CCXT 4.5.97 exposes `fetchMarkets`, `fetchOHLCV`, and `5m` for both `okx` and `kraken`. This confirms client support only, not exchange reachability or market status. |
| Freqtrade adapter recognition | **PASSED** | `freqtrade list-markets --exchange okx --trading-mode spot ...` and Kraken equivalent each logged that the exchange is officially supported and selected its exchange class. |
| DNS resolution | **PASSED** | `www.okx.com` resolved to `172.64.144.82`; `api.kraken.com` resolved to `104.16.14.28`. `getent ahosts api.okx.com` returned no address in this check. |
| Direct OKX public REST connectivity | **FAILED** | HTTPS requests to `www.okx.com/api/v5/public/time`, `/api/v5/public/instruments?instType=SPOT`, and `/api/v5/market/candles?instId=BTC-USDT&bar=5m&limit=3` each ended with curl exit 35, `OpenSSL SSL_connect: SSL_ERROR_SYSCALL`; no HTTP response/body. |
| Direct Kraken public REST connectivity | **FAILED** | HTTPS requests to `/0/public/Time`, filtered `/0/public/AssetPairs`, and `/0/public/OHLC?pair=XBTUSDT&interval=5` each ended with curl exit 35, `OpenSSL SSL_connect: SSL_ERROR_SYSCALL`; no HTTP response/body. |
| OKX requested spot pairs: BTC/USDT, ETH/USDT, SOL/USDT, BNB/USDT, XRP/USDT | **NOT TESTED** | OKX instrument metadata could not be fetched. No current market listing/status for any of the five pairs was observed. |
| Kraken requested spot pairs: BTC/USDT, ETH/USDT, SOL/USDT, BNB/USDT, XRP/USDT | **NOT TESTED** | Kraken AssetPairs could not be fetched in this sandbox check. No current listing/status for any of the five pairs was observed. |
| OKX sample 5m OHLCV | **FAILED** | Direct public candles request failed at TLS; CCXT/Freqtrade were unable to load OKX spot instruments first. Zero candles received. |
| Kraken sample 5m OHLCV | **FAILED** | Direct public OHLC request failed at TLS; CCXT/Freqtrade were unable to load Kraken assets first. Zero candles received. |
| OKX 180-day 5m retrieval through CCXT pagination | **NOT TESTED** | A CCXT `fetch_ohlcv('BTC/USDT', '5m', since=180-days-ago, limit=43200, params={'paginate': True})` attempt could not pass market loading; it raised `NetworkError` at the public instruments request. Zero pages/candles were returned, so historical coverage/pagination is unknown. |
| Kraken 180-day 5m retrieval through CCXT pagination | **NOT TESTED** | The equivalent CCXT request failed while loading Kraken's public `/0/public/Assets` metadata. Zero pages/candles were returned, so no actual pagination test completed. Freqtrade's published Kraken note documents a 720-candle OHLC history limit and recommends `--dl-trades` for longer backtests; this is background documentation, not a successful retrieval here: <https://www.freqtrade.io/en/stable/exchanges/>. |

The exact commands, endpoints, Freqtrade errors, and interpretation are in [`CHATGPT-HANDOFF.md`](CHATGPT-HANDOFF.md), under “OKX primary / Kraken backup public market-data investigation”. The observed TLS resets affect both venues in this sandbox and prevent reaching the requested application-level checks; they do not establish that either exchange is down or that the pair markets are unavailable. No proxy, alternate endpoint, or network-policy workaround was attempted.

The checked-in `user_data/config.json` remains Binance spot with `dry_run: true` and the original five-pair whitelist. The Freqtrade `list-markets --exchange ...` invocations used a command-line exchange override for diagnostics only; no configuration file was edited. No data was downloaded or saved.
