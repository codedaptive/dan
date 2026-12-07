from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def tree_files(team: Team, tree: Path) -> list[str]:
    """The paths the tested tree's revision (@) holds."""
    return host.codeteam_jj.file_list(tree, "@", config=host.jj_config(team))
