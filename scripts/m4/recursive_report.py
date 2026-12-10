#!/usr/bin/env python3
"""Flag non-zero recursive-analysis indicator variance from saved CLI logs."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOG_DIR = ROOT / "user_data/m4/recursive"
SUMMARY = LOG_DIR / "summary.json"
PATTERN = re.compile(r"^\s*[|│]\s*([^|│]+?)\s*[|│](.+)$")
TOLERANCE_PCT = 0.01  # variance at or below 0.01% is treated as converged

def main():
    summary = {}
    for path in sorted(LOG_DIR.glob("*.log")):
        name = path.stem
        flags = []
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            match = PATTERN.match(line)
            if not match:
                continue
            indicator = match.group(1).strip()
            if indicator.lower() in {"indicators", "indicator", "----", ""}:
                continue
            cells = [part.strip().lower() for part in re.split(r"[|│]", match.group(2))]
            changed = []
            for cell in cells:
                if cell in {"", "-"}:
                    continue
                if cell in {"nan%", "nan", "inf%", "-inf%"}:
                    changed.append(cell)
                    continue
                number = re.fullmatch(r"[-+]?\d+(?:\.\d+)?%", cell)
                if number and abs(float(cell[:-1])) > TOLERANCE_PCT:
                    changed.append(cell)
            if changed:
                flags.append({"indicator": indicator, "varying_values": changed})
        text = path.read_text(encoding="utf-8", errors="replace")
        errored = " - ERROR - " in text or "Configuration error" in text
        has_table = any(PATTERN.match(l) for l in text.splitlines())
        no_variance_msg = "No variance on indicator(s) found due to recursive formula" in text
        if errored or not (has_table or no_variance_msg):
            status = "analysis_failed"
        else:
            status = "variance_flagged" if flags else "no_nonzero_variance_parsed"
        summary[name] = {
            "status": status,
            "flags": flags,
            "log": path.name,
        }
        print(f"{name}: {summary[name]['status']} ({len(flags)} indicator rows flagged)")
    SUMMARY.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"Saved recursive variance summary: {SUMMARY.relative_to(ROOT)}")
    print("Review raw logs before changing startup_candle_count; this parser is a flagger, not a pass/fail oracle.")

if __name__ == "__main__":
    main()
