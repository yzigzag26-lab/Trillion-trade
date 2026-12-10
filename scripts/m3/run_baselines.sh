#!/usr/bin/env bash
# M3 baseline backtests. Research window only; holdout (20261010-20261210) untouched.
# Candidates from https://github.com/freqtrade/freqtrade-strategies @ 0e5ccccd543c2b1311b6efe829f419237cb5a26f
# Copy the listed strategies into a scratch user_data/strategies (do NOT add them to the live strategy dir).
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p out
for s in $(cat strategies.txt); do
  freqtrade backtesting -c config.m3-backtest.json --strategy "$s" \
    --timerange 20260612-20261010 --export trades --export-filename "out/$s.json" --cache none > "out/$s.log" 2>&1 \
    && echo "$s ok" || echo "$s FAIL"
done
