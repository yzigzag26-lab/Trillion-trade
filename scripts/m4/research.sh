#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/common.sh"
mkdir -p "$M4_OUT/research"
for strategy in "${M4_CANDIDATES[@]}"; do
  test -s "$M4_STRATEGY_PATH/$strategy.json" || {
    echo "Missing tuned parameter file for $strategy; run hyperopt.sh first." >&2
    exit 3
  }
done
for strategy in "${M4_CANDIDATES[@]}"; do
  echo "== Tuned research backtest: $strategy =="
  ft backtesting \
    --config "$M4_CONFIG" \
    --strategy-path "$M4_STRATEGY_PATH" \
    --strategy "$strategy" \
    --timerange "$M4_RESEARCH_TIMERANGE" \
    --data-format-ohlcv feather \
    --export trades \
    --export-filename "$M4_OUT/research/$strategy.json" \
    2>&1 | tee "$M4_OUT/research/$strategy.log"
done
