"""missing_root_files: the [land] root_files the repo has and a folder lacks, for the checks that run in that folder
(zit_passes, ccjin_zit, cmd_tool_check)."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def missing_root_files(team: Team, folder: Path, skip: tuple[str, ...] = ()) -> list[str]:
    """Each root file path (root_file_paths: globs as their matches, duplicates dropped, first place kept), not in
    skip, that exists under team.repo and not under folder. skip is for a caller with its own line for those names
    (zit_passes' Makefile line)."""
    return [path for path in host.root_file_paths(team)
            if path not in skip and (team.repo / path).exists() and not (folder / path).exists()]
