"""jj_folder_sparse: a folder's sparse paths, or None when it is not a jj or ccwuji folder or they cannot be read, for
zone-tool's clean check (which puts share/ on sys.path)."""

from collections.abc import Mapping
from pathlib import Path
import subprocess

import codeteam_jj
from team_jj_config import team_jj_config


def jj_folder_sparse(root, environ: Mapping[str, str], run=None) -> tuple[str, ...] | None:
    """Return the sparse paths of the jj folder at root, read without a snapshot (codeteam_jj.sparse_list).

    A root with no .jj folder is a ccwuji folder when environ's team history is "ccwuji": its paths are read with
    `git sparse-checkout list`, which needs no team jj config. Otherwise it is None, with no config lookup and no
    call, as when the history cannot be read. None too when no team jj config is found (with .jj), or jj or git fails
    or cannot be started."""
    run = run or subprocess.run
    if not (Path(root) / ".jj").is_dir():
        return _ccwuji_sparse(root, environ, run)
    try:
        return codeteam_jj.sparse_list(root, config=team_jj_config(environ), run=run)
    except (codeteam_jj.JjError, OSError):
        return None


def _ccwuji_sparse(root, environ, run) -> tuple[str, ...] | None:
    try:
        if codeteam_jj.codeteam_jj_history(environ) != "ccwuji":
            return None
        # Run directly rather than through codeteam_jj._git, whose runner refuses a call without a jj config file.
        result = run([codeteam_jj.GIT, "sparse-checkout", "list"], cwd=str(root), capture_output=True, text=True,
                     stdin=subprocess.DEVNULL)
    except (codeteam_jj.JjError, OSError):
        return None
    if result.returncode:
        return None
    return tuple(line.strip().removesuffix("/") for line in result.stdout.splitlines() if line.strip())
