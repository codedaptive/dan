"""The blast answer the interface check reads, from the tool the caller passes as cg (ccting or the codegraph CLI;
both answer the same JSON)."""

import json
import subprocess
from collections.abc import Callable

_NO_ANSWER = "blast gave no answer (no index?): "


def _run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True)


def interface_blast(cg: str, tree: str, base: str,
                    run: Callable | None = None) -> tuple[dict, str | None]:
    """(the parsed `blast` of tree against base, None), or ({}, the error) when it does not answer JSON or cg cannot
    be run; the error ends with the last 200 characters of its stderr, else its stdout, or the OSError's text."""
    try:
        r = (run or _run)([cg, "blast", "-b", base, "-f", "json", "-p", tree])
    except OSError as ex:
        return {}, _NO_ANSWER + str(ex)
    try:
        return json.loads(r.stdout), None
    except ValueError:
        return {}, _NO_ANSWER + (r.stderr or r.stdout).strip()[-200:]
