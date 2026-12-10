#!/usr/bin/env python3
"""Apply M4 gates to captured Freqtrade artifacts; never runs a backtest."""
from __future__ import annotations
import csv, json, sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
REGISTRY_PATH = ROOT / "user_data/strategies/candidates/candidate_registry.json"
STRATEGY_DIR = ROOT / "user_data/strategies/candidates"
ARTIFACTS = ROOT / "user_data/m4"
REPORT_PATH = ROOT / "docs/reports/2026-12-10-M4-report.md"
EXPECTED = ["InformativeSample", "HourBasedStrategy", "AdxSmas", "Strategy001", "Simple"]

def read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"Required M4 artifact missing: {path.relative_to(ROOT)}")
    with path.open(encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ValueError(f"Expected JSON object in {path}")
    return value

def strategy_stats(path: Path, name: str) -> dict[str, float | int]:
    payload = read_json(path)
    root = payload.get("strategy", payload)
    stats = root.get(name) if isinstance(root, dict) and isinstance(root.get(name), dict) else root
    if not isinstance(stats, dict):
        raise ValueError(f"Unrecognized Freqtrade result structure: {path}")
    raw_trades = stats.get("total_trades", stats.get("trades"))
    trades = len(raw_trades) if isinstance(raw_trades, list) else int(raw_trades) if raw_trades is not None else None
    if trades is None:
        raise ValueError(f"Cannot determine trade count in {path}")
    net = stats.get("profit_total")
    if net is not None:
        net_pct = float(net) * 100.0
    elif stats.get("profit_total_pct") is not None:
        net_pct = float(stats["profit_total_pct"])
    else:
        raise ValueError(f"Cannot determine net profit percentage in {path}")
    pf = stats.get("profit_factor")
    dd = stats.get("max_drawdown_account", stats.get("max_drawdown"))
    if pf is None or dd is None:
        raise ValueError(f"Missing profit factor or max drawdown in {path}")
    dd = float(dd)
    dd_pct = dd * 100.0 if abs(dd) <= 1.0 else dd
    wins = stats.get("wins")
    if wins is not None:
        win_rate = float(wins) / trades * 100.0 if trades else 0.0
    elif stats.get("winrate") is not None:
        win_rate = float(stats["winrate"])
        if win_rate <= 1.0:
            win_rate *= 100.0
    else:
        raise ValueError(f"Cannot determine win rate in {path}")
    return {"trades": trades, "net_pct": net_pct, "profit_factor": float(pf),
            "max_dd_pct": dd_pct, "win_rate": win_rate}

def lookahead_is_clean(path: Path) -> bool:
    if not path.is_file():
        raise FileNotFoundError(f"Lookahead CSV missing: {path.relative_to(ROOT)}")
    with path.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise ValueError(f"Lookahead CSV has no result rows: {path}")
    for row in rows:
        bias = row.get("has_bias")
        if bias is not None:
            if str(bias).strip().lower() not in {"false", "0", "no", ""}:
                return False
        else:
            for key in ("biased_indicators", "biased_entry_signals", "biased_exit_signals"):
                value = str(row.get(key, "")).strip()
                if value and value not in {"0", "[]", "{}", "None", "nan"}:
                    return False
    return True

def find_key(value: Any, names: set[str]) -> Any:
    if isinstance(value, dict):
        for key, item in value.items():
            if key in names and item not in (None, "", {}):
                return item
        for item in value.values():
            found = find_key(item, names)
            if found not in (None, "", {}):
                return found
    elif isinstance(value, list):
        for item in value:
            found = find_key(item, names)
            if found not in (None, "", {}):
                return found
    return None

def tuned_parameters(path: Path) -> tuple[float, dict[str, Any]]:
    payload = read_json(path)
    raw_stop = find_key(payload, {"stoploss"})
    if isinstance(raw_stop, dict):
        raw_stop = raw_stop.get("stoploss")
    if raw_stop is None:
        raise ValueError(f"No exported tuned stoploss found in {path}")
    stoploss = float(raw_stop)
    if not -0.08 <= stoploss <= -0.02:
        raise ValueError(f"Tuned stoploss outside M4 range in {path}: {stoploss}")
    roi = find_key(payload, {"minimal_roi", "roi"})
    if not isinstance(roi, dict) or not roi:
        raise ValueError(f"No exported tuned ROI table/parameters found in {path}")
    return stoploss, roi

def pct(value: float) -> str:
    return f"{value:.2f}%"

def main() -> int:
    registry = read_json(REGISTRY_PATH)
    recursive_summary = read_json(ARTIFACTS / "recursive" / "summary.json")
    results = []
    for name in EXPECTED:
        if not (ARTIFACTS / "holdout" / f"{name}.complete").is_file():
            raise RuntimeError(f"Holdout not marked complete exactly once for {name}; refusing evaluation.")
        clean = lookahead_is_clean(ARTIFACTS / "lookahead" / f"{name}.csv")
        research = strategy_stats(ARTIFACTS / "research" / f"{name}.json", name)
        holdout = strategy_stats(ARTIFACTS / "holdout" / f"{name}.json", name)
        stoploss, roi = tuned_parameters(STRATEGY_DIR / f"{name}.json")
        if not (ARTIFACTS / "recursive" / f"{name}.log").is_file() or name not in recursive_summary:
            raise RuntimeError(f"Recursive-analysis evidence missing for {name}")
        recursive_item = recursive_summary[name]
        recursive = f"{recursive_item.get('status', 'unknown')} ({len(recursive_item.get('flags', []))} flagged indicator rows)"
        passed = clean and holdout["net_pct"] > 0 and holdout["profit_factor"] > 1.1 and holdout["max_dd_pct"] < 15.0
        results.append({"strategy": name, "lookahead": clean, "recursive": recursive,
                        "stoploss": stoploss, "roi": roi, "research": research, "holdout": holdout,
                        "pass": passed, "low_confidence": holdout["trades"] < 30})

    survivors = [r for r in results if r["pass"]]
    survivors.sort(key=lambda r: (r["holdout"]["profit_factor"], r["holdout"]["net_pct"]), reverse=True)
    updated = dict(registry)
    updated["_comment"] = "M4 retained candidates. Priority is ranked by untouched holdout profit factor, ties broken by holdout net profit. Paper research only; no live execution."
    updated["m4_status"] = "complete"
    updated["m4_holdout_timerange"] = "20261010-20261210"
    updated["gates"] = {"lookahead_clean": True, "holdout_net_profit_gt": 0, "holdout_profit_factor_gt": 1.1, "holdout_max_drawdown_lt_pct": 15}
    updated["m4_gates"] = {"lookahead_clean": True, "holdout_net_profit_gt": 0,
        "holdout_profit_factor_gt": 1.1, "holdout_max_drawdown_lt_pct": 15,
        "low_confidence_trade_count_lt": 30}
    updated["system_mode"] = "no-signal research mode" if not survivors else "paper research only"
    updated["candidates"] = []
    for priority, item in enumerate(survivors, 1):
        h = item["holdout"]
        updated["candidates"].append({"priority": priority, "strategy": item["strategy"],
            "strategy_file": f'{item["strategy"]}.py', "holdout_trades": h["trades"],
            "holdout_net_pct": round(h["net_pct"], 4), "holdout_profit_factor": round(h["profit_factor"], 5),
            "holdout_max_dd_pct": round(h["max_dd_pct"], 4), "tuned_stoploss": item["stoploss"],
            "roi": item["roi"], "low_confidence": item["low_confidence"]})

    report = ["# M4 — Strategy validation and limited tuning", "",
        f"**Generated:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        "**Mode:** Historical validation / paper research only. No live orders or real funds.",
        "**Research:** 20260612-20261010 · **One-time holdout:** 20261010-20261210", "",
        f"**Outcome: {len(survivors)} of {len(results)} candidates retained.**",
        "Holdout trade counts below 30 are labelled low confidence, not failed solely for sample size.", "",
        "| Candidate | Lookahead | Recursive | Tuned stoploss | ROI | Research trades / net % / PF / DD / win % | Holdout trades / net % / PF / DD / win % | Gate |",
        "|---|---|---|---:|---|---|---|---|"]
    for item in results:
        r, h = item["research"], item["holdout"]
        roi_text = json.dumps(item["roi"], sort_keys=True, separators=(",", ":"))
        low = " · LOW CONFIDENCE" if item["low_confidence"] else ""
        report.append(f'| {item["strategy"]} | {"CLEAN" if item["lookahead"] else "BIAS"} | {item["recursive"]} | '
            f'{item["stoploss"]:.3f} | {roi_text} | {r["trades"]} / {pct(r["net_pct"])} / {r["profit_factor"]:.2f} / {pct(r["max_dd_pct"])} / {pct(r["win_rate"])} | '
            f'{h["trades"]} / {pct(h["net_pct"])} / {h["profit_factor"]:.2f} / {pct(h["max_dd_pct"])} / {pct(h["win_rate"])} | '
            f'{"PASS" if item["pass"] else "FAIL"}{low} |')
    report += ["", "## Decision",
        "No candidates survived. Keep the system in no-signal research mode; do not weaken gates."
            if not survivors else f"{len(survivors)} candidates retained, ranked by holdout profit factor then net profit.",
        "", "Recursive-analysis raw output is in user_data/m4/recursive/. Review indicator variance; command completion alone is not a pass.",
        "The holdout is a historical sample, not a guarantee of future results. This report does not authorize live trading.", ""]
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text("\n".join(report), encoding="utf-8")
    REGISTRY_PATH.write_text(json.dumps(updated, indent=2) + "\n", encoding="utf-8")
    print(f"Report written: {REPORT_PATH.relative_to(ROOT)}")
    print(f"Registry updated: {REGISTRY_PATH.relative_to(ROOT)}")
    print(f"Retained: {len(survivors)} / {len(results)}")
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"M4 evaluation blocked: {exc}", file=sys.stderr)
        raise SystemExit(2)
