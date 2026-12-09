"""jj_folder_sparse: a folder's sparse paths, or None when they cannot be read, for zone-tool's clean check (which
puts share/ on sys.path)."""

from collections.abc import Mapping
from pathlib import Path
import subprocess

import codeteam_jj
from team_jj_config import team_jj_config


def jj_folder_sparse(root, environ: Mapping[str, str], run=None) -> tuple[str, ...] | None:
    """Return the sparse paths of the folder at root; a root with a .jj folder is read by codeteam_jj.sparse_list
    with the team's jj config.

    A root with no .jj folder is a ccwuji folder: its paths are read with `git sparse-checkout list`, which needs no
    team jj config. None, with no config lookup and no call, when environ's team history is refused
    (codeteam_jj_history raises). None too when no team jj config is found (with .jj), or git fails or cannot be
    started."""
    run = run or subprocess.run
    if not (Path(root) / ".jj").is_dir():
        return _ccwuji_sparse(root, environ, run)
    try:
        return codeteam_jj.sparse_list(root, config=team_jj_config(environ), run=run)
    except (codeteam_jj.JjError, OSError):
        return None


def _ccwuji_sparse(root, environ, run) -> tuple[str, ...] | None:
    try:
        # Read for its refusal only: a manifest it cannot read, or a history other than "ccwuji", raises JjError.
        codeteam_jj.codeteam_jj_history(environ)
        # Run directly rather than through codeteam_jj._git, whose runner refuses a call without a jj config file.
        result = run([codeteam_jj.GIT, "sparse-checkout", "list"], cwd=str(root), capture_output=True, text=True,
                     stdin=subprocess.DEVNULL)
    except (codeteam_jj.JjError, OSError):
        return None
    if result.returncode:
        return None
    return tuple(line.strip().removesuffix("/") for line in result.stdout.splitlines() if line.strip())
