from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def index_root(team: Team, folder: Path) -> Path:
    """The folder whose CodeGraph index a range read and G7's affected call use: team.repo when folder/.codegraph
    holds only ccting's index file (tessera.db, `CCTING_DB`; no codegraph.db); otherwise folder when
    folder/.codegraph is present, else team.repo. A symlink counts as present even when broken, and so does a bare
    directory, so a folder index that is not ccting-only and present but unusable never falls through to the repo's:
    function_ranges refuses it instead.

    Why the repo: G7's folder (the integration folder) may have no CodeGraph index, and the codegraph CLI finds an
    index only at or above `-p`; the repo's index is read with the same relative paths, by range reads and by
    g7_owner_zones' `codegraph affected` call alike."""
    index = folder / ".codegraph"
    if host.os.path.lexists(index / host.CCTING_DB) and not host.os.path.lexists(index / "codegraph.db"):
        return team.repo
    return folder if host.os.path.lexists(index) else team.repo
