"""M5 regime detector: 15m EMA50 / EMA200 / ADX (PRD FR-03, TAD section 7).

States
------
* ``trend_up``    ADX > 25 and EMA50 > EMA200
* ``trend_down``  ADX > 25 and EMA50 < EMA200
* ``range``       ADX < 20
* ``transition``  20 <= ADX <= 25, or ADX > 25 with EMA50 == EMA200 -> no new entries
* ``unknown``     any input missing / NaN / non-finite -> no new entries

The 1h higher-timeframe confirmation rule is not specified yet (PRD FR-03), so it is
NOT applied here. It must be defined and tested before it gates entries.
"""
from __future__ import annotations

import math
from typing import Optional

TREND_ADX_GT = 25.0
RANGE_ADX_LT = 20.0

TREND_UP = "trend_up"
TREND_DOWN = "trend_down"
RANGE = "range"
TRANSITION = "transition"
UNKNOWN = "unknown"

NO_ENTRY_REGIMES = frozenset({TRANSITION, UNKNOWN})


def _finite(value: Optional[float]) -> bool:
    try:
        return value is not None and math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def classify_regime(ema50: Optional[float], ema200: Optional[float], adx: Optional[float]) -> str:
    """Classify one confirmed 15m candle. Fail closed on any missing input."""
    if not (_finite(ema50) and _finite(ema200) and _finite(adx)):
        return UNKNOWN
    ema50, ema200, adx = float(ema50), float(ema200), float(adx)
    if adx < 0:
        return UNKNOWN
    if adx > TREND_ADX_GT:
        if ema50 > ema200:
            return TREND_UP
        if ema50 < ema200:
            return TREND_DOWN
        return TRANSITION
    if adx < RANGE_ADX_LT:
        return RANGE
    return TRANSITION


def classify_series(ema50, ema200, adx) -> list[str]:
    """Vectorised helper over equal-length iterables (pandas Series work)."""
    return [classify_regime(a, b, c) for a, b, c in zip(ema50, ema200, adx)]
