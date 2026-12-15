from __future__ import annotations

import sys
from pathlib import Path

from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def cover_paths(ports: LandingPorts, folder: Path, paths: list[str]) -> list[str]:
    """The covers, each once and in `<ccjin> checks --json` order (run in folder with the process environment), of
    every check whose covers hold one of paths (in_cover): the folders those checks hash, which a sparse folder must
    hold for their receipts to be read. A check with covers [] covers the whole repository, which a sparse folder
    cannot hold, so it adds nothing. [] when ccjin is not found, or when its answer cannot be read (one line on stderr
    says so)."""
    ccjin = ports.find_tool("ccjin")[0]
    if not ccjin:
        return []
    checks = ports.ccjin_answer(ccjin, ["checks", "--json"], folder, dict(ports.env))
    if checks is None:
        print(f"ccjin checks --json in {folder} could not be read: the check covers are unknown; no cover is added",
              file=sys.stderr)
        return []
    found = []
    for check in checks:
        covers = check.get("covers") or []
        if covers and ports.in_cover(covers, paths):
            found = list(dict.fromkeys([*found, *covers]))
    return found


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
