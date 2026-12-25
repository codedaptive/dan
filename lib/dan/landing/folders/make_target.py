from __future__ import annotations

from pathlib import Path

from dan.model.errors import ProcessError
from dan.paths.clean_make_env import clean_make_env
from dan.ports.landing import LandingPorts


def make_target(ports: LandingPorts, tree: Path, *args: str) -> dict:
    """Run make with args in tree and return its record. A failed `make -n` probe means the target is absent."""
    row = {"ran": False, "exit": None, "bytes": 0, "command": ["make", *args]}
    try:
        if ports.proc.run(["make", "-n", *args], cwd=str(tree), env=clean_make_env(ports.child_env())).returncode:
            return row | {"absent": True}
        result = ports.proc.run(["make", *args], cwd=str(tree), env=clean_make_env(ports.child_env()))
    except ProcessError as error:
        return row | {"bytes": len(error.output) + len(error.stderr), "error": str(error)}
    return row | {"ran": True, "exit": result.returncode, "bytes": len(result.stdout) + len(result.stderr)}
