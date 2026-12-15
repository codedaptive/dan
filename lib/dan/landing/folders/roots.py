from __future__ import annotations

from pathlib import Path

from dan.landing.checks.inputs import covering_checks
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def cover_paths(ports: LandingPorts, folder: Path, paths: list[str], *, tracked: set[str] | None = None,
                ids: set[str] | None = None) -> list[str]:
    """Each selected check's sparse inputs once, in Jin order, before expansion against the commit."""
    checks = covering_checks(ports, folder, paths, tracked or set(), ids=ids)
    return list(dict.fromkeys(path for _, _, inputs in checks for path in inputs))


def root_file_paths(ports: LandingPorts, team: Team) -> list[str]:
    """Each [land] root_files entry in manifest order: a glob (any of `*?[`) expanded under team.repo in sorted order,
    a literal kept as is; duplicates dropped, first place kept."""
    paths = []
    for p in team.c("root_files", []) or []:
        for path in sorted(ports.files.glob(p, root_dir=team.repo)) if any(ch in p for ch in "*?[") else [p]:
            if path not in paths:
                paths.append(path)
    return paths


def missing_root_files(ports: LandingPorts, team: Team, folder: Path, skip: tuple[str, ...] = ()) -> list[str]:
    """Each root file path (root_file_paths: globs as their matches, duplicates dropped, first place kept), not in
    skip, that exists under team.repo and not under folder. skip is for a caller with its own line for those names
    (zit_passes' Makefile line)."""
    return [path for path in root_file_paths(ports, team)
            if path not in skip and ports.files.exists(team.repo / path) and not ports.files.exists(folder / path)]
