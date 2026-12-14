"""The folder the ledger is read from and written to."""
from pathlib import Path

from dan.model.errors import GitError


def ledger_root(*, ports) -> Path:
    # A lane session's launch script names the folder codeteam's patrol, sweep and push-up read the ledger from
    # (bin/codeteam lane_ledger_dir), so a write lands there whatever the cwd (Orc-Tessera #4340, D481: a coordinator
    # in its ledger/ folder wrote rows the patrol never saw). Else the checkout root, or the current folder outside one.
    named = ports.env.get("CODETEAM_LEDGER_ROOT", "").strip()
    if named:
        return Path(ports.expand(named))
    try:
        return Path(ports.git.root(str(ports.cwd)))
    except GitError:
        return ports.cwd
