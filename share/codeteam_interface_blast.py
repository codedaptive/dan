"""The CodeGraph blast answer the interface check reads."""

import json
import subprocess
from collections.abc import Callable


def _run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True)


def interface_blast(cg: str, tree: str, base: str,
                    run: Callable | None = None) -> tuple[dict, str | None]:
    """(the parsed `blast` of tree against base, None), or ({}, the error) when it does not answer JSON;
    the error ends with the last 200 characters of its stderr, else its stdout."""
    try:
        r = (run or _run)([cg, "blast", "-b", base, "-f", "json", "-p", tree])
        return json.loads(r.stdout), None
    except ValueError:
        return {}, "codegraph blast gave no answer (no index?): " + (r.stderr or r.stdout).strip()[-200:]
