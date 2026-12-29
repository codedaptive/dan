from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import TYPE_CHECKING

from dan.manifest.seat_harness import seat_harness
from dan.model.errors import GitError
from dan.paths.codex_home import codex_home
from dan.paths.manifest_stem import manifest_stem
from dan.runtime.check_team.seat_cwds import seat_cwds
from dan.runtime.codex_seat_folder_trust import codex_seat_folder_trust
from dan.runtime.codex_trust_copy import codex_trust_copy

if TYPE_CHECKING:
    from dan.runtime.session import Session
    from dan.runtime.team import Team


def _codex_seat_cwds(session: Session, team: Team) -> list[Path]:
    data = session.load_json(team.team_file, None) or {}
    keys = [*team.staff(), *data.get("lanes", {})]
    return [cwd for key, (_, cwd) in zip(keys, seat_cwds(session, team.manifest), strict=True)
            if seat_harness(team.m, key) == "codex"]


def _linked_repo_root(session: Session, repo: Path, cwds: list[Path]) -> Path | None:
    """The manifest repository root when a seat folder is in a worktree the repository lists as linked, else None."""
    files = session.ports.files
    git = session.ports.git
    tops = {files.resolve(git.root(str(cwd))) for cwd in cwds
            if files.is_dir(cwd) and git.inside_worktree(str(cwd))}
    if not tops or not git.inside_worktree(str(repo)):
        return None
    linked = git.worktrees(str(repo))[1:]
    return repo if any(not tree.prunable and files.resolve(tree.path) in tops for tree in linked) else None


def _pilot_config(session: Session, root: Path) -> Path:
    files = session.ports.files
    home = codex_home(session.ports.env, files.expanduser)
    config = home / "config.toml"
    if (not Path(session.ports.env["CODEX_HOME"]).is_absolute() or not home.is_relative_to(root)
            or ".." in Path(os.path.normpath(home.relative_to(root))).parts):
        raise ValueError(f"CODEX_HOME {home} must be an absolute path inside the team root {root}")
    if files.is_link(config):
        raise ValueError(f"{config}: is a symlink; project trust is written only to the team's own config")
    real_root = files.resolve(root)
    real_home = files.resolve(home)
    real_config = files.resolve(config)
    if not real_home.is_relative_to(real_root) or not real_config.is_relative_to(real_root):
        raise ValueError(f"CODEX_HOME {config} resolves outside the team root {root}")
    global_home = session.home() / ".codex"
    if real_home.is_relative_to(files.resolve(global_home)) or real_config == files.resolve(global_home / "config.toml"):
        raise ValueError(f"CODEX_HOME {home} must not use the global Codex config")
    return config


def codex_trust_copy_command(session: Session, args: argparse.Namespace) -> str | None:
    """Copy the team's approved hook trust and trust its Codex seat folders; return the refusal, or None when done."""
    files = session.ports.files
    try:
        team = session.Team(args.manifest)
        cwds = _codex_seat_cwds(session, team)
        config = _pilot_config(session, team.root) if cwds else None
        repo_root = _linked_repo_root(session, team.repo, cwds) if config else None
        if config:
            codex_seat_folder_trust(files, team.root, cwds, files.read_text(config), repo_root)
        codex_trust_copy(files, manifest_stem(str(team.manifest)), files.read_bytes(args.approval_profile),
                         environ=session.ports.env, install_path=args.install_path)
        if config:
            trusted = codex_seat_folder_trust(files, team.root, cwds, files.read_text(config), repo_root)
            files.write_atomic(config, trusted, preserve_mode=True)
    except (GitError, OSError, ValueError) as error:
        return f"codex-trust-copy: {error}"
    return None
