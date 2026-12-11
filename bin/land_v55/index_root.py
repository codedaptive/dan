from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def index_root(team: Team, folder: Path) -> Path:
    """The folder whose CodeGraph index a range read and G7's affected call use: folder when folder/.codegraph is
    present, otherwise team.repo (team is read only then). A symlink counts as present even when broken, so a folder
    index that is present but unusable never falls through to the repo's: function_ranges refuses it instead.

    Why the repo: G7's folder (the integration folder) may have no index, and the codegraph CLI finds an index only
    at or above `-p`; the repo's index is read with the same relative paths, by range reads and by g7_owner_zones'
    `codegraph affected` call alike."""
    return folder if host.os.path.lexists(folder / ".codegraph") else team.repo
