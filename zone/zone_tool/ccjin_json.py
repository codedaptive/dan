"""One ccjin call's --json answer, parsed (ccjin_json)."""
import json
import os
import subprocess
from pathlib import Path


def ccjin_json(root: Path, words: list[str]) -> dict:
    """The parsed object of `ccjin <words> --json` run in root: the binary ZONE_CCJIN, else `ccjin` on PATH.

    ccjin's stderr passes through. Output that is not one JSON object is a broken answer: its last lines are
    printed and the answer is ccjin's seam error shape (its crates/cli/JSON.md) with exit 1, so a caller reads it as a
    failure, never as an empty selection."""
    binary = os.environ.get("ZONE_CCJIN", "").strip() or "ccjin"
    out = subprocess.run([binary, *words, "--json"], cwd=root, stdout=subprocess.PIPE, text=True,
                         errors="replace").stdout
    try:
        answer = json.loads(out)
    except ValueError:
        answer = None
    if isinstance(answer, dict):
        return answer
    for line in out.splitlines()[-20:]:
        print(f"  | {line}", flush=True)
    return {"verb": words[0], "error": "broken", "reason": "ccjin's answer is not JSON", "exit": 1, "next": ""}
