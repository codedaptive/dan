"""One ccjin call's --json answer, parsed (ccjin_json)."""
import json
import os
import subprocess
import sys
from pathlib import Path


def ccjin_json(root: Path, words: list[str]) -> dict:
    """The parsed object of `ccjin <words> --json` run in root (for `run -- <command>`, `ccjin run --json --
    <command>`): the binary ZONE_CCJIN, else `ccjin` on PATH.

    ccjin's stderr passes through. Output that is not one JSON object is a broken answer: its last lines are
    printed and the answer is ccjin's seam error shape (its crates/cli/JSON.md) with exit 2, ccjin's own exit for a
    problem: a caller reads it as no verdict, never as a failed check nor as an empty selection. A binary that cannot start (OSError) gets the same shape, its reason
    "ccjin could not start: <error>", also printed as one stderr line, so a caller that reads only the exit (covered,
    commit-record, job submit) still shows the cause."""
    binary = os.environ.get("ZONE_CCJIN", "").strip() or "ccjin"
    # --json goes before a `--`: after it, the word would reach the command `run -- <command>` runs as a check.
    end = words.index("--") if "--" in words else len(words)
    try:
        out = subprocess.run([binary, *words[:end], "--json", *words[end:]], cwd=root, stdout=subprocess.PIPE, text=True,
                             errors="replace").stdout
    except OSError as err:
        reason = f"ccjin could not start: {err}"
        print(reason, file=sys.stderr, flush=True)
        return {"verb": words[0], "error": "broken", "reason": reason, "exit": 2, "next": ""}
    try:
        answer = json.loads(out)
    except ValueError:
        answer = None
    if isinstance(answer, dict):
        return answer
    for line in out.splitlines()[-20:]:
        print(f"  | {line}", flush=True)
    return {"verb": words[0], "error": "broken", "reason": "ccjin's answer is not JSON", "exit": 2, "next": ""}
