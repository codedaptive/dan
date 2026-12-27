from collections.abc import Iterator
from contextlib import contextmanager, suppress
from functools import partial
from pathlib import Path

from dan.failures.append_fault import append_fault
from dan.landing.checks.detached_tree import detached_tree
from dan.landing.shared.fault_notice import fault_notice
from dan.paths.fault_log import fault_log_path
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


@contextmanager
def check_folder(ports: LandingPorts, team: LandingTeam, top: Path, commit: str | None) -> Iterator[Path]:
    """top when commit is None; else a detached tree of team.repo holding only commit, removed on exit, each cleanup
    step that fails one full-tree-cleanup fault line and one stderr line naming its path."""
    if commit is None:
        yield top
        return
    with detached_tree(ports, team, commit, prefix="dan-tool-check-",
                       cleanup_failed=partial(_cleanup_failed, ports, team)) as tree:
        yield tree


def _cleanup_failed(ports: LandingPorts, team: LandingTeam, path: Path, error: Exception) -> None:
    why = " ".join(str(error).splitlines())
    with suppress(Exception):
        record = append_fault(ports.files, ports.clock, fault_log_path(ports.home), tool="ccdan", version="unknown",
                              reason=f"full-tree-cleanup: {why}", folder=str(path), minutes_lost=0)
        fault_notice(ports, team, record)
    with suppress(Exception):
        ports.error(f"tool-check: full-tree-cleanup: {path}: {why}")
