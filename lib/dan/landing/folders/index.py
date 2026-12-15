from __future__ import annotations

from contextlib import suppress
from pathlib import Path

from dan.landing.interface_changes.callers import CCTING_DB
from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def index_root(ports: LandingPorts, team: Team, folder: Path) -> Path:
    """The folder whose CodeGraph index a range read and G7's affected call use: team.repo when folder/.codegraph
    holds only ccting's index file (tessera.db, `CCTING_DB`; no codegraph.db); otherwise folder when
    folder/.codegraph is present, else team.repo. A symlink counts as present even when broken, and so does a bare
    directory, so a folder index that is not ccting-only and present but unusable never falls through to the repo's:
    function_ranges refuses it instead.

    Why the repo: G7's folder (the integration folder) may have no CodeGraph index, and the codegraph CLI finds an
    index only at or above `-p`; the repo's index is read with the same relative paths, by range reads and by
    g7_owner_zones' `codegraph affected` call alike."""
    index = folder / ".codegraph"
    if _present(ports, index / CCTING_DB) and not _present(ports, index / "codegraph.db"):
        return team.repo
    return folder if _present(ports, index) else team.repo


def _present(ports: LandingPorts, path: Path) -> bool:
    return ports.files.exists(path) or ports.files.is_link(path)


def _copy_index(ports: LandingPorts, source: Path, target: Path) -> None:
    """Stage all databases first, then publish the primary last so it marks a complete seed."""
    files = ports.files
    if not files.is_dir(target.parent):
        return
    files.ensure_folder(target)
    staging = Path(files.temporary_folder(parent=target))
    try:
        names = [
            name
            for name in files.list_folder(source)
            if name.endswith(".db") and name != "ccting.db" and is_file(source / name, ports=ports)
        ]
        names.append("ccting.db")
        for name in names:
            ports.backup.snapshot(source / name, staging / name)
        if is_file(source / ".gitignore", ports=ports):
            files.write(target / ".gitignore", files.read_bytes(source / ".gitignore"))
        for name in names:
            files.move_atomic(staging / name, target / name)
    finally:
        files.discard_folder(staging)


def seed_folder(ports: LandingPorts, team: Team, folder: Path, wait: bool = True) -> None:
    """Prefer a synchronous checkout snapshot. Only a missing source permits best-effort Ting init."""
    if not team.c("seed_index", True):
        return
    target = folder / ".ccting"
    if ports.files.exists(target / "ccting.db"):
        return
    repo = getattr(team, "repo", None)
    if repo is not None and is_file(repo / ".ccting" / "ccting.db", ports=ports):
        with suppress(OSError):
            _copy_index(ports, repo / ".ccting", target)
        return
    with suppress(OSError, ProcessError):
        if ports.which(ports.ting):
            argv = [ports.ting, "init", str(folder)]
            if wait:
                ports.proc.run(argv, capture="discard", new_session=True)
            else:
                ports.proc.spawn_detached(argv)
