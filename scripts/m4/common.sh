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
# Optional: M4_ONLY="Simple AdxSmas" limits a run to some candidates (handy on low-spec machines).
if [[ -n "${M4_ONLY:-}" ]]; then
  read -r -a M4_CANDIDATES <<< "$M4_ONLY"
fi
M4_JOBS="${M4_JOBS:-1}"

ft() {
  if [[ "${M4_EXECUTOR:-docker}" == "cli" ]]; then
    freqtrade "$@"
  else
    docker compose run --rm freqtrade "$@"
  fi
}

# Freqtrade 2026.9 ignores --export-filename for backtesting and writes a zip into
# --backtest-directory. Run into a per-strategy directory, then extract the result JSON.
ft_backtest() {
  local strategy="$1" timerange="$2" outdir="$3" dest="$4"
  mkdir -p "$outdir"
  ft backtesting \
    --config "$M4_CONFIG" \
    --strategy-path "$M4_STRATEGY_PATH" \
    --strategy "$strategy" \
    --timerange "$timerange" \
    --data-format-ohlcv feather \
    --export trades \
    --backtest-directory "$outdir"
  python3 - "$outdir" "$dest" <<'PY'
import json, re, sys, zipfile
from pathlib import Path
outdir, dest = Path(sys.argv[1]), Path(sys.argv[2])
zips = sorted(outdir.glob("backtest-result-*.zip"))
if not zips:
    sys.exit(f"No backtest result zip found in {outdir}")
with zipfile.ZipFile(zips[-1]) as zf:
    name = next(n for n in zf.namelist() if re.fullmatch(r"backtest-result-[\d-]+_[\d-]+\.json", n))
    dest.write_text(json.dumps(json.loads(zf.read(name))), encoding="utf-8")
print(f"Extracted {name} -> {dest}")
PY
}
