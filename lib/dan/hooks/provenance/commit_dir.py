import os
import re

from dan.hooks.provenance.running_commit import running_commit
from dan.hooks.words.shell_text import code_only


def commit_dir(ctx, cmd, cwd):
    """The directory the commit runs in: `git -C <dir>`, else the last `cd <dir>` the shell runs before it, else cwd."""
    span = running_commit(cmd)
    if not span:
        return cwd
    cds = list(re.finditer(r"(?:^|[;&|(\n]\s*)cd\s+(\S+)", code_only(cmd)[:span[0]]))
    if cds:
        cwd = os.path.join(cwd, ctx.expand(cmd[slice(*cds[-1].span(1))].strip("'\"")))
    return _git_c_dir(ctx, cmd[span[0]:span[1]], cwd)

def _git_c_dir(ctx, git_cmd, cwd):
    m = re.search(r"\s-C\s+(\S+)", git_cmd)
    return os.path.join(cwd, ctx.expand(m.group(1).strip("'\""))) if m else cwd
