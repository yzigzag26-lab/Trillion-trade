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
