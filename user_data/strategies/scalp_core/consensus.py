"""M5 consensus engine (PRD FR-03, TAD section 7).

Rules
-----
1. Only candidates listed in the registry's ``candidates`` (i.e. that passed M4) may vote.
2. Style eligibility: ``trend`` candidates vote only in trend regimes, and only in the
   trend's direction; ``mean_reversion`` candidates vote only in ``range``.
3. Missing data (vote is None/NaN) excludes that candidate for this candle.
4. At least ``MIN_VOTES`` (2) eligible, independent logic families must agree on the
   same direction on the same candle close.
5. Any conflicting direction among eligible votes, an uncertain regime, or too few
   eligible candidates -> no entry.
6. The entry tag comes from the highest-priority agreeing candidate (TAD rule 7).
Every decision records who voted and who was excluded, with reasons.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Mapping, Optional

from .regime import NO_ENTRY_REGIMES, RANGE, TREND_DOWN, TREND_UP

MIN_VOTES = 2
LONG = "long"
SHORT = "short"
STYLES = {"trend", "mean_reversion"}


@dataclass(frozen=True)
class Candidate:
    name: str
    style: str
    priority: int
    logic_family: str


@dataclass
class Decision:
    enter: bool
    direction: Optional[str]
    regime: str
    agreeing: list[str] = field(default_factory=list)
    excluded: dict[str, str] = field(default_factory=dict)
    reason: str = ""
    entry_tag: Optional[str] = None


def load_candidates(registry: Mapping) -> list[Candidate]:
    """Read validated candidates from the registry; malformed entries are skipped."""
    out: list[Candidate] = []
    for item in registry.get("candidates", []) or []:
        name = item.get("strategy")
        style = item.get("style")
        if not name or style not in STYLES:
            continue
        try:
            priority = int(item.get("priority"))
        except (TypeError, ValueError):
            continue
        out.append(Candidate(name, style, priority, str(item.get("logic_family") or name)))
    return sorted(out, key=lambda c: c.priority)


def _normalise_vote(vote) -> Optional[str]:
    if vote is None:
        return None
    if isinstance(vote, float) and math.isnan(vote):
        return None
    vote = str(vote).strip().lower()
    return vote if vote in {LONG, SHORT, "none"} else None


def _eligible(c: Candidate, regime: str) -> tuple[bool, str]:
    if c.style == "trend":
        if regime in (TREND_UP, TREND_DOWN):
            return True, ""
        return False, f"trend strategy not eligible in {regime}"
    if regime == RANGE:
        return True, ""
    return False, f"mean-reversion strategy not eligible in {regime}"


def decide(regime: str, votes: Mapping[str, object], candidates: list[Candidate],
           can_short: bool = False) -> Decision:
    """Combine one candle's candidate votes into a single entry decision."""
    d = Decision(enter=False, direction=None, regime=regime)
    if regime in NO_ENTRY_REGIMES:
        d.reason = f"no entry: regime {regime}"
        for c in candidates:
            d.excluded[c.name] = f"regime {regime}"
        return d
    if len(candidates) < MIN_VOTES:
        d.reason = f"no entry: insufficient validated strategies ({len(candidates)} < {MIN_VOTES})"
        return d

    by_dir: dict[str, list[Candidate]] = {LONG: [], SHORT: []}
    for c in candidates:
        ok, why = _eligible(c, regime)
        if not ok:
            d.excluded[c.name] = why
            continue
        if c.name not in votes:
            d.excluded[c.name] = "missing data"
            continue
        vote = _normalise_vote(votes[c.name])
        if vote is None:
            d.excluded[c.name] = "missing data"
            continue
        if vote == "none":
            d.excluded[c.name] = "no signal"
            continue
        if c.style == "trend" and (
            (regime == TREND_UP and vote != LONG) or (regime == TREND_DOWN and vote != SHORT)
        ):
            d.excluded[c.name] = f"{vote} vote against {regime}"
            continue
        by_dir[vote].append(c)

    if by_dir[LONG] and by_dir[SHORT]:
        d.reason = "no entry: conflicting directions"
        return d
    direction = LONG if by_dir[LONG] else SHORT if by_dir[SHORT] else None
    if direction is None:
        d.reason = "no entry: no eligible votes"
        return d
    agreeing = by_dir[direction]
    families = {c.logic_family for c in agreeing}
    d.agreeing = [c.name for c in agreeing]
    if len(families) < MIN_VOTES:
        d.reason = f"no entry: {len(families)} independent vote(s) < {MIN_VOTES}"
        return d
    if direction == SHORT and not can_short:
        d.reason = "no entry: short consensus but shorting disabled (spot)"
        return d
    d.enter, d.direction = True, direction
    top = min(agreeing, key=lambda c: c.priority)
    d.entry_tag = f"consensus:{top.name}+{len(agreeing) - 1}"
    d.reason = f"entry: {len(agreeing)} agree {direction} in {regime}"
    return d
