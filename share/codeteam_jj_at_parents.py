"""jj_at_parents: the parent commit IDs of a jj folder's @, or None when they cannot be read, for jj_seen_changes
(zone-tool's clean check, which puts share/ on sys.path) and for land's uncommitted check
(bin/land_v55/uncommitted.py, its _partner_delta)."""

from collections.abc import Mapping
import subprocess

import codeteam_jj
from team_jj_config import team_jj_config


def jj_at_parents(root, environ: Mapping[str, str], run=None) -> list[str] | None:
    """Return @'s parent commit IDs in jj's order (the first is the one git HEAD names), read without a snapshot.

    None when no team jj config is found, and when jj fails or cannot be started."""
    try:
        # codeteam_jj has no public reader for @'s parents; _jj is its one runner for every jj command.
        return codeteam_jj._jj(["--ignore-working-copy", "log", "--no-graph", "-r", "@", "-T",
                                'parents.map(|p| p.commit_id()).join("\\n")'], root, team_jj_config(environ),
                               run or subprocess.run).stdout.splitlines()
    except (codeteam_jj.JjError, OSError):
        return None
