"""One ccjin call's --json answer, with each `run` logged for the after count (ccjin_run_log)."""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from zone_tool._zone_dir import _zone_dir
from zone_tool.ccjin_json import ccjin_json
from zone_tool.ledger_root import ledger_root

# SPEC-tatertot-stage5's after count reads these from ccjin's answer (INTERFACE "Counting runs"), nested under saved.
_SAVED = ("runs_made", "runs_answered")
# A failed run's answer keys that say why, copied as ccjin gave them.
_DETAILS = ("error", "path", "paths", "reason")


def ccjin_run_log(root: Path, words: list[str], call=None) -> dict:
    """call(root, words)'s answer, unchanged, or with call None ccjin_json(root, words) keeping ccjin's last
    20 stderr lines (its stderr passed on once it answers); a `run` also appends one row to
    ledger_root()/ledger/reports/ccjin-runs.jsonl.

    The row: time, zone, words, exit, and saved's runs_made and runs_answered where the answer has them. When the
    exit is not 0 it also has the answer's "error", "path", "paths" and "reason", each where the answer has it,
    and, when ccjin wrote to its stderr (call None only), "stderr", those last lines in order. Without
    CODETEAM_LEDGER_ROOT, or when the write fails, one line on stderr and no row; nothing on stdout."""
    tail: list[str] = []
    answer = ccjin_json(root, words, stderr_tail=tail) if call is None else call(root, words)
    if words[0] != "run":
        return answer
    # ledger_root falls back to the git top or the cwd, a request folder that is removed: rows written there are lost.
    if not os.environ.get("CODETEAM_LEDGER_ROOT", "").strip():
        print("ccjin-runs: CODETEAM_LEDGER_ROOT is not set; this run is not logged", file=sys.stderr, flush=True)
        return answer
    saved = answer.get("saved", {})
    row = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "zone": _zone_dir(), "words": words,
           "exit": answer.get("exit")}
    # Copied only when ccjin gave them: an invented 0 would count as a real run answered or made.
    row.update({key: saved[key] for key in _SAVED if key in saved})
    if answer.get("exit") != 0:
        row.update({key: answer[key] for key in _DETAILS if key in answer})
        if tail:
            row["stderr"] = tail
    # CODETEAM_LEDGER_ROOT is the lane folder for a lane without a ref on a landing team (INTERFACE "the ledger files
    # are git-excluded"); the coordinator's reports, beside stage5-before-runs.md, are under its ledger/.
    reports = ledger_root() / "ledger" / "reports"
    try:
        reports.mkdir(parents=True, exist_ok=True)
        with (reports / "ccjin-runs.jsonl").open("a") as log:
            log.write(json.dumps(row) + "\n")
    except OSError as error:
        print(f"ccjin-runs: not logged: {error}", file=sys.stderr, flush=True)
    return answer
