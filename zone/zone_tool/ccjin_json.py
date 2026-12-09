"""One ccjin call's --json answer, parsed (ccjin_json)."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

# How many of ccjin's last stderr lines a stderr_tail keeps.
_TAIL = 20


def ccjin_json(root: Path, words: list[str], stderr_tail: list[str] | None = None) -> dict:
    """The parsed object of `ccjin <words> --json` run in root (for `run -- <command>`, `ccjin run --json --
    <command>`): the binary ZONE_CCJIN, else `ccjin` on PATH.

    ccjin's stderr passes through. Output that is not one JSON object is a broken answer: its last lines are
    printed and the answer is ccjin's seam error shape (its crates/cli/JSON.md) with exit 2, ccjin's own exit for a
    problem: a caller reads it as no verdict, never as a failed check nor as an empty selection. A binary that cannot start (OSError) gets the same shape, its reason
    "ccjin could not start: <error>", also printed as one stderr line, so a caller that reads only the exit (covered,
    commit-record, job submit) still shows the cause.

    ccjin runs to its end, however long it takes.

    stderr_tail, an empty list, gets ccjin's last 20 stderr lines (newlines stripped, in order). Its stderr goes to a
    file, passed on once ccjin answers. The answer is the same either way."""
    binary = os.environ.get("ZONE_CCJIN", "").strip() or "ccjin"
    # --json goes before a `--`: after it, the word would reach the command `run -- <command>` runs as a check.
    end = words.index("--") if "--" in words else len(words)
    argv = [binary, *words[:end], "--json", *words[end:]]
    try:
        if stderr_tail is None:
            out = subprocess.run(argv, cwd=root, stdout=subprocess.PIPE, text=True, errors="replace").stdout
        else:
            out = _tailed(argv, root, stderr_tail)
    except OSError as err:
        return _broken(words, f"ccjin could not start: {err}")
    try:
        answer = json.loads(out)
    except ValueError:
        answer = None
    if isinstance(answer, dict):
        return answer
    for line in out.splitlines()[-20:]:
        print(f"  | {line}", flush=True)
    return {"verb": words[0], "error": "broken", "reason": "ccjin's answer is not JSON", "exit": 2, "next": ""}


def _tailed(argv: list[str], root: Path, tail: list[str]) -> str:
    """ccjin's stdout, with the stderr it wrote to a file copied to ours once it ends and its last _TAIL lines kept
    in tail. subprocess.run kills and waits for ccjin on any exception, so no caller goes on under a live ccjin."""
    with tempfile.TemporaryFile("w+", errors="replace") as err:
        out = subprocess.run(argv, cwd=root, stdout=subprocess.PIPE, stderr=err, text=True, errors="replace").stdout
        err.seek(0)
        text = err.read()
    sys.stderr.write(text)
    sys.stderr.flush()
    tail.extend(text.splitlines()[-_TAIL:])
    return out


def _broken(words: list[str], reason: str) -> dict:
    """ccjin's seam error shape with reason, which is also printed as one stderr line."""
    print(reason, file=sys.stderr, flush=True)
    return {"verb": words[0], "error": "broken", "reason": reason, "exit": 2, "next": ""}
