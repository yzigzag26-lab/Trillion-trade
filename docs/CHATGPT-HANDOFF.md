# ChatGPT handoff — Trillion-trade M1 environment

Updated: 2026-12-09

This note captures the previous M1 environment work so a future ChatGPT/Agent Mode session can continue without repeating discovery or overstating what was verified. The canonical detailed status is [`M1-STATUS.md`](M1-STATUS.md); this note is a concise handoff, not a substitute for it.

## Project boundaries

- Trillion-trade is a Freqtrade market-analysis and paper-trading project.
- Binance **spot** market data only; fixed pairs: BTC/USDT, ETH/USDT, SOL/USDT, BNB/USDT, XRP/USDT.
- Main timeframe: 5m; intended context timeframe: 15m; historical research goal: 180 days.
- Paper wallet: 1,000 USDT; maximum 3 simultaneous simulated positions.
- `dry_run: true` is mandatory. Never enable live trading, use real credentials, request trading/withdrawal keys, or place real orders.
- Do not publish the API/FreqUI or secrets. Telegram and Freqtrade API are not configured for M1.
- `ScalpConsensus` is deliberately a fail-closed placeholder. It currently emits no entries; don't treat it as a validated strategy or implement later milestones without their research/test gates.

## What was completed and merged

M1 changes were committed on `arena/5a91120f-trillion-trade` as `fb5eb8c` and merged to `main` in PR [#1](https://github.com/yzigzag26-lab/Trillion-trade/pull/1).

- Added `requirements-m1.txt`, a pinned Python 3.11 runtime package snapshot including Freqtrade 2026.9 and TA-Lib.
- Extended `.github/workflows/m1-config-check.yml` to install the pinned runtime and validate config and strategy discovery.
- Fixed current Freqtrade schema validation by omitting partial Telegram/API config objects instead of adding dummy credentials.
- Removed the redundant `--strategy-path` from `docker-compose.yml`, which caused duplicate strategy discovery.
- Updated M1 tests and documented evidence/limitations in `docs/M1-STATUS.md`.

## Verified facts from the previous session

Environment was an Arena-managed ephemeral Debian 12 x86_64 sandbox with Python 3.11.2, Git 2.39.5, about 3.8 GiB RAM and 20 GiB free disk. Freqtrade 2026.9, CCXT 4.5.97 and TA-Lib 0.8.4 installed successfully in an ignored `.venv`. Docker was not installed.

Passed: 6 unit tests, JSON syntax, `pip check`, Freqtrade `show-config`, and strategy discovery (`ScalpConsensus`, status `OK`, no duplicate). The resolved config showed dry-run mode, spot mode, all five fixed pairs and max-open-trades 3.

Not passed: calls to Binance's public API were reset/blocked in that sandbox. A one-day BTC/USDT 5m data download saved no data. `freqtrade trade ... --dry-run` entered dry-run mode but failed startup when Binance markets could not load. The 180-day target was not attempted. Docker/Compose was not tested. GitHub Actions was pending when the prior report was written; check current PR/check status rather than assume it passed.

## Latest public Binance connectivity check — 2026-12-09

This was rerun in the active Arena sandbox after reinstalling the pinned runtime in `.venv`. All requests were to **public Binance spot market-data endpoints**; no API keys, account endpoints, or trading calls were used.

### PASSED / FAILED / BLOCKED summary

| Check | Result | Evidence |
|---|---|---|
| Freqtrade/CCXT runtime available | **PASSED** | Reinstalled from `requirements-m1.txt`; Freqtrade 2026.9 and CCXT 4.5.97 launched. |
| DNS for `api.binance.com` | **PASSED** | `getent ahosts api.binance.com` resolved IPv4 `18.238.229.202` (CloudFront CNAME shown by `getent`). This is not a DNS failure. |
| HTTPS to public Binance API | **FAILED** | `curl` TLS handshake ended with `SSL_ERROR_SYSCALL`; no HTTP response/status was received. |
| Public ping | **FAILED** | CCXT `NetworkError` on `/api/v3/ping`. |
| BTC/USDT ticker | **FAILED** | Public `ticker/price?symbol=BTCUSDT` request returned CCXT `NetworkError`; no ticker value was retrieved. |
| BTC/USDT 5m OHLCV sample | **FAILED** | Public `klines?symbol=BTCUSDT&interval=5m&limit=3` request returned CCXT `NetworkError`; zero candles were received. |
| Freqtrade market metadata | **FAILED** | `freqtrade list-markets` could not load Binance `/api/v3/exchangeInfo`; exit code 2. |
| Dry-run startup in this run | **BLOCKED / NOT TESTED** | The requested condition (“if connectivity works”) was not met, so no startup attempt was made in this run. The earlier session's dry-run attempt entered dry-run mode but failed on the same market-metadata request. |

### Commands and observed output

DNS lookup:

```console
$ getent ahosts api.binance.com
18.238.229.202  STREAM d3h36i1mno13q3.cloudfront.net
18.238.229.202  DGRAM
18.238.229.202  RAW
```

Direct public REST checks (none returned an HTTP status/body):

```console
$ curl --max-time 15 --silent --show-error --include https://api.binance.com/api/v3/ping
curl: (35) OpenSSL SSL_connect: SSL_ERROR_SYSCALL in connection to api.binance.com:443

$ curl --max-time 15 --silent --show-error --include 'https://api.binance.com/api/v3/ticker/price?symbol=BTCUSDT'
curl: (35) OpenSSL SSL_connect: SSL_ERROR_SYSCALL in connection to api.binance.com:443

$ curl --max-time 15 --silent --show-error --include 'https://api.binance.com/api/v3/klines?symbol=BTCUSDT&interval=5m&limit=3'
curl: (35) OpenSSL SSL_connect: SSL_ERROR_SYSCALL in connection to api.binance.com:443
```

Exact CCXT check logic (8-second per-request timeout; a fresh unauthenticated Binance client for each check):

```python
import socket
import ccxt

host = "api.binance.com"
print("CCXT_VERSION", ccxt.__version__)
print("DNS", [(x[4][0], x[0]) for x in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)])
checks = [
    ("public_ping", lambda ex: ex.public_get_ping()),
    ("market_metadata_load_markets", lambda ex: ex.load_markets()),
    ("public_btcusdt_ticker", lambda ex: ex.public_get_ticker_price({"symbol": "BTCUSDT"})),
    ("public_btcusdt_5m_ohlcv_3_candles", lambda ex: ex.public_get_klines({"symbol": "BTCUSDT", "interval": "5m", "limit": 3})),
    ("ccxt_fetch_ticker_BTC_USDT", lambda ex: ex.fetch_ticker("BTC/USDT")),
    ("ccxt_fetch_ohlcv_BTC_USDT_5m", lambda ex: ex.fetch_ohlcv("BTC/USDT", timeframe="5m", limit=3)),
]
for label, request in checks:
    ex = ccxt.binance({"enableRateLimit": False, "timeout": 8000, "options": {"defaultType": "spot"}})
    try:
        result = request(ex)
        if label == "market_metadata_load_markets":
            summary = f"{len(result)} markets; BTC/USDT={'BTC/USDT' in result}"
        elif label == "ccxt_fetch_ohlcv_BTC_USDT_5m":
            summary = repr(result[:3])
        else:
            summary = repr(result)[:500]
        print(label, "SUCCESS", summary)
    except Exception as exc:
        print(label, "ERROR", type(exc).__name__, repr(str(exc))[:1000])
    finally:
        ex.close()
```

Observed with CCXT 4.5.97:

```text
public_ping ERROR NetworkError 'binance GET https://api.binance.com/api/v3/ping'
market_metadata_load_markets ERROR NetworkError 'binance GET https://api.binance.com/api/v3/exchangeInfo'
public_btcusdt_ticker ERROR NetworkError 'binance GET https://api.binance.com/api/v3/ticker/price?symbol=BTCUSDT'
public_btcusdt_5m_ohlcv_3_candles ERROR NetworkError 'binance GET https://api.binance.com/api/v3/klines?symbol=BTCUSDT&interval=5m&limit=3'
ccxt_fetch_ticker_BTC_USDT ERROR NetworkError 'binance GET https://api.binance.com/api/v3/exchangeInfo'
ccxt_fetch_ohlcv_BTC_USDT_5m ERROR NetworkError 'binance GET https://api.binance.com/api/v3/exchangeInfo'
```

Freqtrade metadata command:

```console
$ .venv/bin/freqtrade list-markets --config user_data/config.json --base BTC --quote USDT
...
Instance is running with dry_run enabled
Using CCXT 4.5.97
... ExchangeNotAvailable: binance GET https://api.binance.com/api/v3/exchangeInfo
... ClientConnectorError: Cannot connect to host api.binance.com:443 ssl:default [None]
... ConnectionResetError
... ERROR - Cannot get markets. Reason: Markets were not loaded.
$ echo $?
2
```

### Network diagnosis

`/etc/resolv.conf` points at `8.8.8.8`, DNS resolution succeeds, and no HTTP/HTTPS proxy variables were set. The observed failure occurs during TLS/TCP connection establishment (curl `SSL_ERROR_SYSCALL`; aiohttp `ClientConnectorError`/`ConnectionResetError`; CCXT `NetworkError`), before an HTTP response. This is consistent with outbound egress filtering/reset in the sandbox, not a DNS lookup failure. The sandbox has restricted outbound destinations; Binance is not reachable from this environment. We cannot distinguish a specific firewall device from the sandbox's egress policy from inside the container, and no attempt was made to bypass it.

**Outcome:** No ticker or candle values were obtained; market metadata is inaccessible here. Keep `dry_run: true`. Retry in a network environment explicitly permitting Binance public HTTPS egress. Do not add credentials, switch endpoints to evade the restriction, or relax any project safety controls.

## Reproduce and continue

From the repository root in Linux with Python 3.11 and network access to PyPI:

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install --requirement requirements-m1.txt
.venv/bin/freqtrade show-config --config user_data/config.json
.venv/bin/freqtrade list-strategies --config user_data/config.json
.venv/bin/python -m unittest discover -s tests -v
```

To retest external access, begin with a small public-data download and only then attempt dry-run startup:

```bash
.venv/bin/freqtrade download-data --config user_data/config.json --pairs BTC/USDT --timeframes 5m --days 1
.venv/bin/freqtrade trade --config user_data/config.json --strategy ScalpConsensus --dry-run
```

If Binance access still fails, report the exact egress/connection error; do not change exchange, pairs, strategy safety, or trading mode to work around it. Docker testing requires a host where Docker is available.

## Branch and handoff workflow

The prior M1 PR is merged. In the new Arena session, continue only on the active branch named in the latest Arena branch note. Do not recreate or push to a different branch. If more work is requested, validate it, commit to that active branch, push it, and open a PR against `main`; merge only when explicitly requested. Do not claim CI or runtime checks passed without checking their current results.

## OKX primary / Kraken backup public market-data investigation — 2026-12-09

### Scope and safety

- Tested OKX first, then Kraken as backup, against public unauthenticated market-data endpoints only.
- No API keys, accounts, private endpoints, order endpoints, live trading, or real orders were used.
- No project exchange/configuration or architecture changes were made. `user_data/config.json` remains Binance spot, fixed five-pair whitelist, and `dry_run: true`.
- The Freqtrade `list-markets` checks supplied `--exchange okx` / `--exchange kraken` as command-line diagnostic overrides. They did not edit the checked-in config.
- This work was performed on the active Arena branch. It is already separate from `main`; no branch was created or switched.

### Runtime and adapter support

Recreated the ignored `.venv` from `requirements-m1.txt` (installation succeeded). Runtime: Python 3.11.2, Freqtrade 2026.9, CCXT 4.5.97. In CCXT 4.5.97, both `okx` and `kraken` report `fetchMarkets=True`, `fetchOHLCV=True`, and a supported `5m` timeframe. Freqtrade's two `list-markets` commands recognized each venue as officially supported and selected the `Okx` / `Kraken` adapter classes. These are **PASSED** software-support checks only; they do not prove API connectivity, pair availability, or data retrieval.

### Test matrix

| Test | Result | Evidence |
|---|---|---|
| OKX DNS | **PASSED** | `getent ahosts www.okx.com` returned `172.64.144.82`. `getent ahosts api.okx.com` returned no address; CCXT's configured public host is `www.okx.com`. |
| OKX public endpoint connectivity | **FAILED** | `curl` to public time, spot instruments, and BTC 5m candles each failed with exit 35: `OpenSSL SSL_connect: SSL_ERROR_SYSCALL` to `www.okx.com:443`; no HTTP status/body. |
| OKX requested pairs (BTC, ETH, SOL, BNB, XRP / USDT) | **NOT TESTED** | Could not retrieve `/api/v5/public/instruments?instType=SPOT`; therefore no per-pair market status was verified. |
| OKX sample 5m candle retrieval | **FAILED** | Direct candle endpoint failed at TLS. CCXT/Freqtrade market loading failed before CCXT could resolve `BTC/USDT`; zero candles received. |
| OKX 180-day 5m pagination | **NOT TESTED** | A CCXT `fetch_ohlcv` request with `since` 180 days ago, `limit=43200`, and `params={'paginate': True}` failed during initial market loading with `NetworkError` on `/api/v5/public/instruments?instType=SPOT`. No pages or candles returned; actual coverage is unknown. |
| Kraken DNS | **PASSED** | `getent ahosts api.kraken.com` returned `104.16.14.28`. |
| Kraken public endpoint connectivity | **FAILED** | `curl` to public Time, filtered AssetPairs, and 5-minute OHLC each failed with exit 35: `OpenSSL SSL_connect: SSL_ERROR_SYSCALL` to `api.kraken.com:443`; no HTTP status/body. |
| Kraken requested pairs (BTC, ETH, SOL, BNB, XRP / USDT) | **NOT TESTED** | Could not retrieve public AssetPairs through the sandbox; no per-pair status was verified in this run. |
| Kraken sample 5m candle retrieval | **FAILED** | Direct OHLC endpoint failed at TLS. CCXT/Freqtrade market loading failed before resolving `BTC/USDT`; zero candles received. |
| Kraken 180-day 5m pagination | **NOT TESTED** | The equivalent CCXT request failed while loading `/0/public/Assets`; no pages/candles returned. Freqtrade's published exchange note documents Kraken's 720-candle OHLC limit and recommends downloading trades for longer backtests (<https://www.freqtrade.io/en/stable/exchanges/>). This documented limitation was not independently exercised in this network-blocked run. |

### Exact direct endpoint probes

OKX:

```text
https://www.okx.com/api/v5/public/time
https://www.okx.com/api/v5/public/instruments?instType=SPOT
https://www.okx.com/api/v5/market/candles?instId=BTC-USDT&bar=5m&limit=3
```

Kraken:

```text
https://api.kraken.com/0/public/Time
https://api.kraken.com/0/public/AssetPairs?pair=XBTUSDT%2CETHUSDT%2CSOLUSDT%2CBNBUSDT%2CXRPUSDT&assetVersion=1
https://api.kraken.com/0/public/OHLC?pair=XBTUSDT&interval=5
```

All six curl requests returned the same transport-level error (no exchange HTTP response):

```text
curl: (35) OpenSSL SSL_connect: SSL_ERROR_SYSCALL in connection to <host>:443
```

Representative Freqtrade/CCXT evidence:

```text
OKX Freqtrade list-markets:
Exchange "okx" is officially supported by the Freqtrade development team.
Using CCXT 4.5.97
ExchangeNotAvailable: okx GET https://www.okx.com/api/v5/public/instruments?instType=SPOT
ClientConnectorError: Cannot connect to host www.okx.com:443 ssl:default [None]
ConnectionResetError

Kraken Freqtrade list-markets:
Exchange "kraken" is officially supported by the Freqtrade development team.
Using CCXT 4.5.97
ExchangeNotAvailable: kraken GET https://api.kraken.com/0/public/Assets
ClientConnectorError: Cannot connect to host api.kraken.com:443 ssl:default [None]
ConnectionResetError

CCXT synchronous attempts:
OKX market discovery / 5m OHLCV / 180d paginated OHLCV:
NetworkError 'okx GET https://www.okx.com/api/v5/public/instruments?instType=SPOT'
Kraken market discovery / 5m OHLCV / 180d paginated OHLCV:
NetworkError 'kraken GET https://api.kraken.com/0/public/Assets'
```

### Outcome

DNS succeeded for the hosts used by the clients, but TLS connections to both exchanges were reset before an HTTP response. This prevents a reliable market or historical-data conclusion. It does **not** prove that either exchange is down or that any pair is unavailable. There is no verified ticker, market list, sample candle, or 180-day dataset from this run. The requests were not retried through proxies, alternate hosts, or other workarounds.

No change was made to exchange selection, pairs, milestones, strategy, or configuration. Existing Binance settings remain intact and `dry_run: true` is preserved.
