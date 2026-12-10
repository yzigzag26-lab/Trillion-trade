#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/common.sh"
if [[ -d "$M4_OUT/holdout" ]] && find "$M4_OUT/holdout" -name '*.started' -print -quit | grep -q .; then
  echo "Refusing to tune after holdout access has started." >&2
  exit 2
fi
mkdir -p "$M4_OUT/hyperopt"
for strategy in "${M4_CANDIDATES[@]}"; do
  echo "== Hyperopt: $strategy (research window only; ROI + stoploss) =="
  ft hyperopt \
    --config "$M4_CONFIG" \
    --strategy-path "$M4_STRATEGY_PATH" \
    --strategy "$strategy" \
    --timerange "$M4_RESEARCH_TIMERANGE" \
    --data-format-ohlcv feather \
    --spaces roi stoploss \
    --hyperopt-loss ProfitDrawDownHyperOptLoss \
    --epochs 300 \
    --random-state 20261210 \
    --job-workers "$M4_JOBS" \
    2>&1 | tee "$M4_OUT/hyperopt/$strategy.log"
  test -s "$M4_STRATEGY_PATH/$strategy.json" || {
    echo "Expected hyperopt parameter export missing: $M4_STRATEGY_PATH/$strategy.json" >&2
    exit 3
  }
done
