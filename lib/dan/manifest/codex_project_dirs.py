from collections.abc import Iterable, Mapping
from pathlib import Path


def codex_project_dirs(root: str | Path, repo: str | Path, staff_cwds: Mapping[str, str | Path],
                       lane_cwds: Iterable[str | Path], session_dirs: Iterable[str | Path]) -> frozenset[str]:
    own_cwds = (repo if name == "orc" else cwd for name, cwd in staff_cwds.items())
    return frozenset(map(str, (root, *own_cwds, *lane_cwds, *session_dirs)))
