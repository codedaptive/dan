"""commit_header: a commit's parents and message, read with git."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def commit_header(folder: Path, rev: str, cfg: Path) -> tuple[list[str], list[str]]:
    """rev's parents, and the lines of its message as git gives them (unstripped), read in folder."""
    first, *message = host.codeteam_jj._git(["log", "-1", "--format=%P%n%B", rev], folder, cfg, None
                                            ).stdout.splitlines()
    return first.split(), message
