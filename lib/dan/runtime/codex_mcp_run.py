from collections.abc import Mapping
from pathlib import Path

from dan.model.process import Result
from dan.ports.proc import Proc


def codex_mcp_run(proc: Proc, codex: str, home: Path, environ: Mapping[str, str], *args: str) -> Result:
    result = proc.run([codex, "mcp", *args], env={**environ, "CODEX_HOME": str(home)})
    if result.returncode:
        raise RuntimeError(f"codex mcp {' '.join(args[:2])}: exit {result.returncode} {result.error_text()}")
    return result
