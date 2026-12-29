"""The version a Codex binary reports."""
from __future__ import annotations

import re

from dan.model.errors import ProcessError
from dan.ports.proc import Proc


def codex_version(proc: Proc, codex: str) -> str | None:
    """None when `codex --version` does not start, finish in time, exit 0 or print a codex-cli version."""
    try:
        result = proc.run([codex, "--version"], timeout=5)
    except ProcessError:
        return None
    match = re.fullmatch(r"codex-cli (\d\S*)", result.text().strip())
    return match[1] if match and result.returncode == 0 else None
