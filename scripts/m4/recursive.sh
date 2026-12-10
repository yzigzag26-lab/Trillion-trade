#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/common.sh"
mkdir -p "$M4_OUT/recursive"
for strategy in "${M4_CANDIDATES[@]}"; do
  echo "== Recursive analysis: $strategy (BTC/USDT, research window) =="
  ft recursive-analysis \
    --config "$M4_CONFIG" \
    --strategy-path "$M4_STRATEGY_PATH" \
    --strategy "$strategy" \
    --timerange "$M4_RESEARCH_TIMERANGE" \
    --data-format-ohlcv feather \
    --pairs BTC/USDT \
    --startup-candle 199 499 999 1999 \
    2>&1 | tee "$M4_OUT/recursive/$strategy.log"
done
python scripts/m4/recursive_report.py
