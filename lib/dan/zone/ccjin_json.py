"""One ccjin call's --json answer, parsed (ccjin_json)."""
import sys
from pathlib import Path

from dan.model.errors import ProcessError
from dan.zone.ccjin_nested import run_env

# How many of ccjin's last stderr lines a stderr_tail keeps.
_TAIL = 20


def ccjin_json(root: Path, words: list[str], stderr_tail: list[str] | None = None, *, ports) -> dict:
    """The parsed object of `ccjin <words> --json` run in root (for `run -- <command>`, `ccjin run --json --
    <command>`): the binary ZONE_CCJIN, else `ccjin` on PATH.

    ccjin's stderr passes through. Output that is not one JSON object is a broken answer: its last lines are
    printed and the answer is ccjin's seam error shape (its crates/cli/JSON.md) with exit 2, ccjin's own exit for a
    problem: a caller reads it as no verdict, never as a failed check nor as an empty selection. A binary that cannot start (OSError) gets the same shape, its reason
    "ccjin could not start: <error>", also printed as one stderr line, so a caller that reads only the exit (covered,
    commit-record, job submit) still shows the cause.

    ccjin runs to its end, however long it takes.

    stderr_tail, an empty list, gets ccjin's last 20 stderr lines (newlines stripped, in order). The adapter passes stderr on
    once ccjin answers. The answer is the same either way."""
    try:
        env = run_env(root, ports=ports) if words[0] == "run" else ports.env
        answer, output, errors = ports.jin.answer(root, words, env=env, tail=stderr_tail is not None)
    except ProcessError as err:
        return _broken(words, f"ccjin could not start: {err}")
    if stderr_tail is not None:
        sys.stderr.write(errors)
        sys.stderr.flush()
        stderr_tail.extend(errors.splitlines()[-_TAIL:])
    if answer is not None:
        return answer
    for line in output.splitlines()[-_TAIL:]:
        print(f"  | {line}", flush=True)
    return {"verb": words[0], "error": "broken", "reason": "ccjin's answer is not JSON", "exit": 2, "next": ""}


def _broken(words: list[str], reason: str) -> dict:
    """ccjin's seam error shape with reason, which is also printed as one stderr line."""
    print(reason, file=sys.stderr, flush=True)
    return {"verb": words[0], "error": "broken", "reason": reason, "exit": 2, "next": ""}
