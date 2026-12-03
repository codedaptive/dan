"""One ccjin call's --json answer, parsed (ccjin_json)."""
import json
import os
import subprocess
import sys
import tempfile
import warnings
from pathlib import Path

# How many of ccjin's last stderr lines a stderr_tail keeps.
_TAIL = 20


def ccjin_json(root: Path, words: list[str], timeout: float | None = None,
               stderr_tail: list[str] | None = None) -> dict:
    """The parsed object of `ccjin <words> --json` run in root (for `run -- <command>`, `ccjin run --json --
    <command>`): the binary ZONE_CCJIN, else `ccjin` on PATH.

    ccjin's stderr passes through. Output that is not one JSON object is a broken answer: its last lines are
    printed and the answer is ccjin's seam error shape (its crates/cli/JSON.md) with exit 2, ccjin's own exit for a
    problem: a caller reads it as no verdict, never as a failed check nor as an empty selection. A binary that cannot start (OSError) gets the same shape, its reason
    "ccjin could not start: <error>", also printed as one stderr line, so a caller that reads only the exit (covered,
    commit-record, job submit) still shows the cause.

    timeout None waits for ccjin however long it takes. With timeout (seconds) only the wait is bounded: ccjin runs
    in a session of its own with its stdout and its stderr each in a file, so a ccjin still running holds neither of
    the caller's output streams open; its stderr is passed on once it answers. When it has not answered within timeout
    it is left running to its own end, untouched, nothing of its stderr is passed on, and the answer is the same broken
    shape, its reason "ccjin <verb> did not answer within <timeout> s", printed as one stderr line.

    stderr_tail, an empty list, gets ccjin's last 20 stderr lines (newlines stripped, in order) when there is no
    timeout; with timeout it is not filled. Its stderr goes to a file, passed on once ccjin answers. The answer is
    the same either way."""
    binary = os.environ.get("ZONE_CCJIN", "").strip() or "ccjin"
    # --json goes before a `--`: after it, the word would reach the command `run -- <command>` runs as a check.
    end = words.index("--") if "--" in words else len(words)
    argv = [binary, *words[:end], "--json", *words[end:]]
    try:
        if timeout is not None:
            out = _bounded(argv, root, timeout)
        elif stderr_tail is None:
            out = subprocess.run(argv, cwd=root, stdout=subprocess.PIPE, text=True, errors="replace").stdout
        else:
            out = _tailed(argv, root, stderr_tail)
    except OSError as err:
        return _broken(words, f"ccjin could not start: {err}")
    if out is None:
        return _broken(words, f"ccjin {words[0]} did not answer within {timeout:g} s")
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


def _bounded(argv: list[str], root: Path, timeout: float) -> str | None:
    """ccjin's stdout, read from the file it writes to, with the stderr it wrote to its other file copied to ours;
    or None when it did not finish within timeout: it is then left running to its own end, both files stay open to it
    after ours close, and nothing of its stderr is copied."""
    with (tempfile.TemporaryFile("w+", errors="replace") as out,
          tempfile.TemporaryFile("w+", errors="replace") as err):
        proc = subprocess.Popen(argv, cwd=root, stdout=out, stderr=err, text=True, start_new_session=True)
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            pass
        else:
            err.seek(0)
            sys.stderr.write(err.read())
            sys.stderr.flush()
            out.seek(0)
            return out.read()
    # The child is not waited for or killed. Dropping the last reference puts it on subprocess's list of running
    # children, which each later Popen reaps once it has ended. Popen's finaliser would warn (ResourceWarning) that
    # the child is still running; that is expected here, so the warning is silenced.
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ResourceWarning)
        del proc
    return None


def _broken(words: list[str], reason: str) -> dict:
    """ccjin's seam error shape with reason, which is also printed as one stderr line."""
    print(reason, file=sys.stderr, flush=True)
    return {"verb": words[0], "error": "broken", "reason": reason, "exit": 2, "next": ""}
