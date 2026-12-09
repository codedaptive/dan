"""root_file_paths: the [land] root_files as paths, each glob given as its matches (missing_root_files, ensure_ccwuji_repo)."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def root_file_paths(team: Team) -> list[str]:
    """Each [land] root_files entry in manifest order: a glob (any of `*?[`) expanded under team.repo in sorted order,
    a literal kept as is; duplicates dropped, first place kept."""
    paths = []
    for p in team.c("root_files", []) or []:
        for path in sorted(host.glob.glob(p, root_dir=team.repo)) if any(ch in p for ch in "*?[") else [p]:
            if path not in paths:
                paths.append(path)
    return paths
