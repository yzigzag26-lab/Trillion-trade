"""Auto-improver.

Two parts:

1. learn()  - runs after every scan. Reads closed signals from the journal
   (including 'shadow' signals that were held back) and:
     * blocks a setup on a coin when its recent signals lose on average,
     * unblocks it when its recent shadow signals turn positive again,
     * raises a setup's minimum score when low-score signals keep losing.
2. tune()   - runs about once a week. Tries a small grid of settings on the
   past TRAIN_DAYS, then checks the best one on the most recent TEST_DAYS that
   it never saw. A new setting is kept only if it also wins on that newer data.

Every change is written to the state file's history with the reason.
It never places orders and never increases risk per trade.
"""
from __future__ import annotations

import itertools
import json
import os
import time
from datetime import datetime, timezone

import pandas as pd

from . import sim
from .setups import PULLBACK, BOUNCE, DEFAULT_PARAMS, params_with

STATE_FILE = os.getenv("SCANNER_STATE", "scanner_state.json")
WINDOW = 50        # look at the most recent N closed signals per group
MIN_N = 20         # need this many before blocking or unblocking anything
MIN_N_SCORE = 15   # per score bucket
TUNE_EVERY_DAYS = 7
TRAIN_DAYS, TEST_DAYS = 45, 14

GRID = {
    PULLBACK: {"pb_target_r": [1.0, 1.5, 2.0], "pb_rsi_hi": [55.0, 60.0, 65.0], "pb_stop_atr": [0.2, 0.5]},
    BOUNCE: {"rb_rsi_max": [25.0, 30.0], "rb_target_frac": [0.7, 1.0], "rb_stop_atr": [0.3, 0.6]},
}


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def load_state(path: str = STATE_FILE) -> dict:
    if os.path.exists(path):
        with open(path) as f:
            st = json.load(f)
    else:
        st = {}
    st.setdefault("params", {})
    st.setdefault("blocked", [])
    st.setdefault("min_score", {})
    st.setdefault("last_tune", 0)
    st.setdefault("history", [])
    return st


def save_state(st: dict, path: str = STATE_FILE) -> None:
    st["history"] = st["history"][-200:]
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(st, f, indent=2)
    os.replace(tmp, path)


def _log(st: dict, msg: str) -> str:
    st["history"].append({"time": _now(), "change": msg})
    return msg


def is_allowed(st: dict, symbol: str, setup: str, score: int) -> bool:
    if f"{setup}:{symbol}" in st["blocked"] or f"{setup}:*" in st["blocked"]:
        return False
    return score >= int(st["min_score"].get(setup, 0))


# ---------- 1. learn from closed signals ----------

def learn(closed: pd.DataFrame, st: dict) -> list[str]:
    """closed: DataFrame of closed signals (symbol, setup, score, pnl_pct, closed_time)."""
    changes: list[str] = []
    if closed.empty:
        return changes
    closed = closed.sort_values("closed_time")

    def decide(key: str, g: pd.DataFrame):
        g = g.tail(WINDOW)
        if len(g) < MIN_N:
            return
        avg = g["pnl_pct"].mean()
        if avg < 0 and key not in st["blocked"]:
            st["blocked"].append(key)
            changes.append(_log(st, f"blocked {key}: avg {avg*100:+.2f}% over last {len(g)}"))
        elif avg > 0 and key in st["blocked"]:
            st["blocked"].remove(key)
            changes.append(_log(st, f"unblocked {key}: avg {avg*100:+.2f}% over last {len(g)}"))

    for setup, g in closed.groupby("setup"):
        decide(f"{setup}:*", g)
        for sym, gs in g.groupby("symbol"):
            decide(f"{setup}:{sym}", gs)
        # minimum score: lowest threshold whose signals are positive with enough samples
        recent = g.tail(WINDOW * 2)
        best, best_avg = None, 0.0
        for t in range(0, 4):  # threshold with the best average (ties go to the lower one)
            sub = recent[recent["score"] >= t]
            if len(sub) >= MIN_N_SCORE and sub["pnl_pct"].mean() > best_avg + 1e-12:
                best, best_avg = t, sub["pnl_pct"].mean()
        cur = int(st["min_score"].get(setup, 0))
        if best is not None and best != cur:
            st["min_score"][setup] = best
            changes.append(_log(st, f"{setup} min score {cur} -> {best}"))
    return changes


# ---------- 2. weekly walk-forward tuning ----------

def _grid(setup: str):
    keys = list(GRID[setup])
    for combo in itertools.product(*(GRID[setup][k] for k in keys)):
        yield dict(zip(keys, combo))


def tune(st: dict, symbols, data_by_sym: dict | None = None, now_ms: int | None = None) -> list[str]:
    now_ms = now_ms or int(time.time() * 1000)
    data_by_sym = data_by_sym or sim.load(symbols, TRAIN_DAYS + TEST_DAYS)
    split = now_ms - TEST_DAYS * sim.DAY
    train_start = split - TRAIN_DAYS * sim.DAY
    changes: list[str] = []
    current = params_with(st["params"])

    def run(P, a, b, setup):
        rows = []
        for sym, d in data_by_sym.items():
            rows += [r for r in sim.simulate(sym, d, P, a, b) if r["setup"] == setup]
        return sim.summarize(rows)

    for setup in (PULLBACK, BOUNCE):
        cur_train = run(current, train_start, split, setup)
        best_p, best_train = None, cur_train
        for g in _grid(setup):
            P = dict(current, **g)
            if all(current[k] == v for k, v in g.items()):
                continue
            r = run(P, train_start, split, setup)
            if r["n"] >= 30 and r["total"] > best_train["total"]:
                best_p, best_train = P, r
        if best_p is None:
            changes.append(_log(st, f"tune {setup}: kept current settings (nothing beat them on training data)"))
            continue
        cur_test = run(current, split, now_ms, setup)
        new_test = run(best_p, split, now_ms, setup)
        diff = {k: best_p[k] for k in GRID[setup] if best_p[k] != current[k]}
        if new_test["n"] >= 15 and new_test["avg"] > 0 and new_test["total"] > cur_test["total"]:
            st["params"].update(diff)
            current.update(diff)
            changes.append(_log(st, f"tune {setup}: adopted {diff}; test {new_test['n']} signals, "
                                    f"avg {new_test['avg']*100:+.2f}% vs current {cur_test['avg']*100:+.2f}%"))
        else:
            changes.append(_log(st, f"tune {setup}: rejected {diff}; it won on training but not on the newest "
                                    f"{TEST_DAYS} days (test avg {new_test['avg']*100:+.2f}%, n={new_test['n']})"))
    st["last_tune"] = now_ms
    return changes


def tune_due(st: dict, now_ms: int | None = None) -> bool:
    now_ms = now_ms or int(time.time() * 1000)
    return now_ms - int(st.get("last_tune", 0)) >= TUNE_EVERY_DAYS * sim.DAY


def status(st: dict) -> str:
    p = params_with(st["params"])
    changed = {k: v for k, v in p.items() if v != DEFAULT_PARAMS[k]}
    lines = ["Improver state",
             f"Blocked: {', '.join(st['blocked']) or 'none'}",
             f"Min score: {st['min_score'] or 'none'}",
             f"Settings changed from default: {changed or 'none'}",
             "Recent changes:"]
    lines += [f"  {h['time']}  {h['change']}" for h in st["history"][-10:]] or ["  none"]
    return "\n".join(lines)
