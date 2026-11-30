"""missing_root_files: the [land] root_files the repo has and a folder lacks, for the checks that run in that folder
(zit_passes, ccjin_zit, cmd_tool_check)."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def missing_root_files(team: Team, folder: Path, skip: tuple[str, ...] = ()) -> list[str]:
    """Each [land] root_files entry (a glob, any of `*?[`, expanded under team.repo in sorted order; a literal kept as
    is), not in skip, that exists under team.repo and not under folder; duplicates dropped, first place kept. skip is
    for a caller with its own line for those names (zit_passes' Makefile line)."""
    missing = []
    for p in team.c("root_files", []) or []:
        for path in sorted(host.glob.glob(p, root_dir=team.repo)) if any(ch in p for ch in "*?[") else [p]:
            if path in skip or path in missing:
                continue
            if (team.repo / path).exists() and not (folder / path).exists():
                missing.append(path)
    return missing
