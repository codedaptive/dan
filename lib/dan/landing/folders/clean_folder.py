from __future__ import annotations

from pathlib import Path

from dan.landing.shared.run_make import run_make
from dan.model.process import Result
from dan.ports.landing import LandingPorts

CLEAN_FAILED = 8


def clean_folder(ports: LandingPorts, rec: dict, tree: Path) -> Result:
    """Run `make clean` in the request folder tree before its removal and return its result; a failed clean is
    reported on stderr with its exit and make's output, and the removal goes on."""
    result = run_make(ports, tree, "clean", f"ZONE_ROOT={tree}")
    if result.returncode:
        output = f"{result.text()}{result.error_text()}".rstrip()
        ports.emit(f"{rec['wo']}: make clean exited {result.returncode} in {tree}; removing it\n{output}",
                   file=ports.stderr())
    return result
