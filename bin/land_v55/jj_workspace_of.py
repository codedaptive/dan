from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def jj_workspace_of(team: Team, tree: Path) -> bool:
    """Whether tree is a jj workspace of team.repo: its .jj/repo is a file naming team.repo's .jj/repo. False for a
    folder that is gone, and for one holding no jj workspace or another repo's."""
    pointer = host.Path(tree) / ".jj" / "repo"
    expected = (host.Path(team.repo) / ".jj" / "repo").resolve()
    return pointer.is_file() and (pointer.parent / pointer.read_text().strip()).resolve() == expected
