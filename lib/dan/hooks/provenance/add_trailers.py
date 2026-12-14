import re

from dan.hooks.provenance.running_commit import running_commit


def add_trailers(cmd, add):
    """cmd with any provenance trailer the model wrote itself removed, and add put after the `git commit` it runs."""
    cmd = re.sub(r"""\s--trailer[\s=]+(?:'(?:Agent|Model|Effort|Worktree)\s*[:=][^']*'|"(?:Agent|Model|Effort|Worktree)\s*[:=][^"]*"|(?:Agent|Model|Effort|Worktree)[:=]\S*)""", "", cmd, flags=re.I)
    span = running_commit(cmd)
    return cmd[:span[1]] + add + cmd[span[1]:] if span else cmd
