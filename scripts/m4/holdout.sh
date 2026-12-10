#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/common.sh"
mkdir -p "$M4_OUT/holdout"
# Preflight every candidate before the first holdout candle is evaluated.
for strategy in "${M4_CANDIDATES[@]}"; do
  test -s "$M4_STRATEGY_PATH/$strategy.json" || {
    echo "Missing tuned parameter file for $strategy; holdout remains untouched." >&2
    exit 3
  }
  test -s "$M4_OUT/research/$strategy.json" || {
    echo "Missing tuned research backtest for $strategy; holdout remains untouched." >&2
    exit 3
  }
  test -s "$M4_OUT/recursive/$strategy.log" || {
    echo "Missing recursive-analysis output for $strategy; holdout remains untouched." >&2
    exit 3
  }
  test -s "$M4_OUT/hyperopt/$strategy.log" || {
    echo "Missing hyperopt output for $strategy; holdout remains untouched." >&2
    exit 3
  }
  test -s "$M4_OUT/lookahead/$strategy.csv" || {
    echo "Missing lookahead output for $strategy; holdout remains untouched." >&2
    exit 3
  }
done
test -s "$M4_OUT/recursive/summary.json" || { echo "Missing recursive variance summary; holdout remains untouched." >&2; exit 3; }
if grep -q '"analysis_failed"' "$M4_OUT/recursive/summary.json"; then
  echo "Recursive analysis failed for at least one candidate; fix it before touching the holdout." >&2
  exit 3
fi
for strategy in "${M4_CANDIDATES[@]}"; do
  started="$M4_OUT/holdout/$strategy.started"
  completed="$M4_OUT/holdout/$strategy.complete"
  result="$M4_OUT/holdout/$strategy.json"
  if [[ -f "$completed" ]]; then
    echo "Already completed once; skipping $strategy."
    continue
  fi
  if [[ -f "$started" || -f "$result" ]]; then
    echo "A previous holdout attempt started or left output for $strategy. Refusing to rerun; inspect manually." >&2
    exit 4
  fi
  # Lock before invoking Freqtrade: interrupted runs are never silently repeated.
  printf 'started_utc=%s\nstrategy=%s\ntimerange=%s\n' "$(date -u +%FT%TZ)" "$strategy" "$M4_HOLDOUT_TIMERANGE" > "$started"
  echo "== ONE-TIME holdout backtest: $strategy =="
  ft_backtest "$strategy" "$M4_HOLDOUT_TIMERANGE" "$M4_OUT/holdout/$strategy" "$result" \
    2>&1 | tee "$M4_OUT/holdout/$strategy.log"
  printf 'completed_utc=%s\n' "$(date -u +%FT%TZ)" > "$completed"
done
