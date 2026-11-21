"""The folder the ledger is read from and written to."""
import os
import subprocess
from pathlib import Path

from zone_tool.top import top


def ledger_root() -> Path:
    # A lane session's launch script names the folder codeteam's patrol, sweep and push-up read the ledger from
    # (bin/codeteam lane_ledger_dir), so a write lands there whatever the cwd (Orc-Tessera #4340, D481: a coordinator
    # in its ledger/ folder wrote rows the patrol never saw). Else the checkout root, or the current folder outside one.
    named = os.environ.get("CODETEAM_LEDGER_ROOT", "").strip()
    if named:
        return Path(named).expanduser()
    try:
        return top()
    except subprocess.CalledProcessError:
        return Path.cwd()
