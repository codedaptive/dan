"""codeteam-check-team's rows for R-41 item 1 (docs/RULINGS.md): every code package folder sits in a lane.

Standalone: codeteam-check-team loads this file by path, so it reads nothing of bin/codeteam's namespace.
"""
from __future__ import annotations

host: object  # this file is not in this folder's FILES and reads no host

import importlib.util
import subprocess
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path


def package_checks(repo: Path, lanes: Sequence[Mapping]) -> list[tuple[bool, str, str]]:
    """One FIX row per code package folder no lane covers, or one PASS row when none (R-41), read at repo's HEAD;
    one FIX row, not a raise, when repo's tracked files cannot be listed. Rows are (ok, what, hint) for check-team's
    say."""
    try:
        lines = _rule()(repo, "HEAD", lanes)
    except (subprocess.CalledProcessError, OSError) as e:
        return [(False, f"code packages not checked: listing {repo}'s tracked files failed ({e})",
                 "check the manifest's repo")]
    return ([(False, line, "add a lane whose path, glob or owns covers it (R-41)") for line in lines]
            or [(True, "every code package sits in a lane (R-41)", "")])


def _rule() -> Callable[[Path, str, Sequence[Mapping]], list[str]]:
    """unowned_packages from this folder's unowned_packages.py, loaded by path at call time."""
    spec = importlib.util.spec_from_file_location("unowned_packages",
                                                  Path(__file__).resolve().parent / "unowned_packages.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.unowned_packages
