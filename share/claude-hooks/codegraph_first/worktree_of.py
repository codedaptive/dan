import os
import re


def worktree_of(cwd, cmd):
    """The git root the agent is working in, for the suggested commands (a leading `cd <dir>` counts)."""
    import subprocess
    here = cwd
    m = re.match(r"\s*cd\s+(\"[^\"]+\"|'[^']+'|[^\s;&|]+)", cmd)
    if m:
        d = os.path.expanduser(m.group(1).strip("\"'"))
        here = d if os.path.isabs(d) else os.path.join(cwd, d)
    try:
        r = subprocess.run(["git", "-C", here, "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=3)
        return r.stdout.strip() or "<your worktree>"
    except Exception:
        return "<your worktree>"
