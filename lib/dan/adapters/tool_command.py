"""Land callers keep the completed process, including its argv, status and decoded streams."""

import subprocess
from collections.abc import Mapping
from pathlib import Path


def run_tool(
    args: list[str], *, cwd: Path | None = None, env: Mapping[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True)
