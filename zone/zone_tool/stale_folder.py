"""stale_folder: the refusal for a jj folder whose working copy moved while its files stayed, for zone-tool's test and
job submit."""
from collections.abc import Mapping
import functools
from pathlib import Path
import re
import subprocess

import codeteam_jj
from codeteam_jj_folder_sparse import JJ_DEADLINE
from team_jj_config import team_jj_config

_OPERATION = re.compile(r'^Current operation: OperationId\("([0-9a-f]+)"\)', re.MULTILINE)


def stale_folder(root, environ: Mapping[str, str]) -> str | None:
    """Return the refusal text when the jj folder at root is stale, else None.

    Stale is read from jj's operation log, without a snapshot or an update (every call passes --ignore-working-copy):
    @'s commit at the operation at which the folder's files were last written (the one `jj debug working-copy` names),
    against @'s commit now. A join, a zone move or a partner's change made from another
    folder moves @ that way while the files on disk and git's HEAD and index stay; either parent of a merge moving
    counts, which a git HEAD comparison would miss.
    Fails open (None, so the run goes ahead as it would without the check) for a root with no .jj folder, when no
    team jj config is found, when jj fails, times out or cannot be started, when the operation line does not parse,
    and when that operation can no longer be read (garbage-collected). The landing gate gets the check too: land's own
    rewrites of a folder run jj in it, which updates it, so a stale folder there was moved from elsewhere."""
    if not (Path(root) / ".jj").is_dir():
        return None
    try:
        # codeteam_jj has no public reader for @ at an operation; _jj is its one runner for every jj command.
        jj = functools.partial(codeteam_jj._jj, cwd=root, config=team_jj_config(environ),
                               run=functools.partial(subprocess.run, timeout=JJ_DEADLINE))
        op = _OPERATION.search(jj(["--ignore-working-copy", "debug", "working-copy"]).stdout)
        if op is None:
            return None
        at = ["log", "--no-graph", "-r", "@", "-T", "commit_id"]
        old = jj(["--ignore-working-copy", "--at-op", op[1], *at]).stdout.strip()
        new = jj(["--ignore-working-copy", *at]).stdout.strip()
    except (codeteam_jj.JjError, subprocess.TimeoutExpired, OSError):
        return None
    if old == new:
        return None
    return (f"zone-test: REFUSED: this jj folder is stale: its working copy moved from {old[:12]} to {new[:12]} "
            "(a join, a zone move or a partner's change made from another folder) while its files stayed, so no "
            "record answers and no run tests them.\n"
            "First save any edit made since the folder's last jj command (`jj workspace update-stale` keeps such an "
            "edit only in a divergent commit), then run `jj workspace update-stale` in this folder and run again.")
