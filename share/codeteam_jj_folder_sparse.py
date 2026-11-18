"""jj_folder_sparse: a folder's jj sparse paths, or None when it is not a jj folder or they cannot be read, for
zone-tool's clean check (which puts share/ on sys.path)."""

from collections.abc import Mapping
import functools
from pathlib import Path
import subprocess

import codeteam_jj
from team_jj_config import team_jj_config

# jj sparse list reads one small file and finishes well under a second; the bound only ends a jj that never returns.
JJ_DEADLINE = 30


def jj_folder_sparse(root, environ: Mapping[str, str], run=None) -> tuple[str, ...] | None:
    """Return the sparse paths of the jj folder at root, read without a snapshot (codeteam_jj.sparse_list).

    None for a root with no .jj folder (no config lookup, no jj call), and when no team jj config is found, jj
    fails, times out or cannot be started."""
    if not (Path(root) / ".jj").is_dir():
        return None
    try:
        config = team_jj_config(environ)
        return codeteam_jj.sparse_list(root, config=config,
                                       run=run or functools.partial(subprocess.run, timeout=JJ_DEADLINE))
    except (codeteam_jj.JjError, subprocess.TimeoutExpired, OSError):
        return None
