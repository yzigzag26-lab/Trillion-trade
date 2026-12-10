#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/common.sh"
mkdir -p "$M4_OUT/lookahead"
for strategy in "${M4_CANDIDATES[@]}"; do
  echo "== Lookahead analysis: $strategy (research window only) =="
  ft lookahead-analysis \
    --config "$M4_CONFIG" \
    --strategy-path "$M4_STRATEGY_PATH" \
    --strategy "$strategy" \
    --timerange "$M4_RESEARCH_TIMERANGE" \
    --data-format-ohlcv feather \
    --lookahead-analysis-exportfilename "$M4_OUT/lookahead/$strategy.csv" \
    2>&1 | tee "$M4_OUT/lookahead/$strategy.log"
done
