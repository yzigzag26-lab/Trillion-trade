#!/usr/bin/env bash
set -euo pipefail
M4_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$M4_ROOT"
M4_RESEARCH_TIMERANGE="20260612-20261010"
M4_HOLDOUT_TIMERANGE="20261010-20261210"
M4_CONFIG="user_data/config.m4.json"
M4_STRATEGY_PATH="user_data/strategies/candidates"
M4_CANDIDATES=(InformativeSample HourBasedStrategy AdxSmas Strategy001 Simple)
M4_OUT="user_data/m4"

ft() {
  if [[ "${M4_EXECUTOR:-docker}" == "cli" ]]; then
    freqtrade "$@"
  else
    docker compose run --rm freqtrade "$@"
  fi
}
