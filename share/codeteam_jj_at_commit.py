"""jj_at_commit: a jj folder's @ commit ID and the paths @ changes, or None when they cannot be read, for
jj_seen_changes (zone-tool's clean check, which puts share/ on sys.path) and for land's uncommitted check
(bin/land_v55/uncommitted.py:47, in its _partner_delta)."""

from collections.abc import Mapping
import functools
import subprocess

import codeteam_jj
from codeteam_jj_folder_sparse import JJ_DEADLINE
from team_jj_config import team_jj_config


def jj_at_commit(root, environ: Mapping[str, str], run=None) -> tuple[str, set[str]] | None:
    """Return (@'s commit ID (in a colocated folder, a git SHA), the paths @ changes against its merged parents, a
    rename's source and target both), read without a snapshot.

    None when no team jj config is found, when jj fails, times out or cannot be started, and when it prints no ID."""
    try:
        # codeteam_jj's resolve_revision reads @ with a snapshot; _jj, its one runner for every jj call, reads it
        # here with --ignore-working-copy. One read gives the ID, then each changed file's source and path
        # (`diff --name-only` prints only a rename's target).
        at, *own = codeteam_jj._jj(
            ["--ignore-working-copy", "log", "--no-graph", "-r", "@", "-T",
             'commit_id ++ "\\n" ++ self.diff().files().map(|f| f.source().path() ++ "\\n" ++ f.path() ++ "\\n")'
             '.join("")'],
            root, team_jj_config(environ),
            run or functools.partial(subprocess.run, timeout=JJ_DEADLINE)).stdout.split("\n")
    except (codeteam_jj.JjError, subprocess.TimeoutExpired, OSError):
        return None
    # split("\n"), not splitlines(): splitlines also breaks on \x0c and other separators a path may hold.
    return (at, set(own) - {""}) if at else None
