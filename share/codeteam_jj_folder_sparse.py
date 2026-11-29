"""jj_folder_sparse: a folder's jj sparse paths, or None when it is not a jj folder or they cannot be read, for
zone-tool's clean check (which puts share/ on sys.path)."""

from collections.abc import Mapping
from pathlib import Path
import subprocess

import codeteam_jj
from team_jj_config import team_jj_config


def jj_folder_sparse(root, environ: Mapping[str, str], run=None) -> tuple[str, ...] | None:
    """Return the sparse paths of the jj folder at root, read without a snapshot (codeteam_jj.sparse_list).

    None for a root with no .jj folder (no config lookup, no jj call), and when no team jj config is found, jj
    fails or cannot be started."""
    if not (Path(root) / ".jj").is_dir():
        return None
    try:
        return codeteam_jj.sparse_list(root, config=team_jj_config(environ), run=run or subprocess.run)
    except (codeteam_jj.JjError, OSError):
        return None
