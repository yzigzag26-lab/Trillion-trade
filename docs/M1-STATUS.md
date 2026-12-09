# M1 implementation status — environment and safe configuration

## Implemented
- Binance spot configuration with the five fixed MVP pairs.
- `dry_run: true`, 1,000 USDT virtual wallet, 5m timeframe, and three-position cap.
- Empty exchange credentials; no trade or withdrawal keys.
- Telegram and API server disabled for M1.
- Static pair list; no dynamic pair substitution.
- `ScalpConsensus` placeholder intentionally emits no entries until later strategy validation milestones are complete.
- Dependency-free configuration safety tests and a GitHub Actions workflow.
- Docker Compose definition for a later runtime smoke test.

## Local validation performed in the assistant execution environment
- `python -m unittest discover -s tests -v`: 6 tests passed.
- `python -m json.tool user_data/config.json`: passed.

## Not yet verified
- Freqtrade image pull / installation and actual runtime startup.
- Binance market-data connectivity and pair availability.
- Runtime config as interpreted by the installed Freqtrade version.

The execution environment used for these checks had no outbound network access and no Docker CLI, so it could not install or launch Freqtrade. Do not mark the M1 exit gate complete until the Docker/Freqtrade smoke test is run in GitHub Actions or another connected Linux environment and the active runtime configuration confirms `dry_run: true`.

## Run later in a connected Linux environment

```bash
docker compose pull
docker compose run --rm freqtrade show-config --config /freqtrade/user_data/config.json
docker compose up -d
docker compose logs -f freqtrade
```

Keep the service in dry-run mode. Do not add exchange credentials.
