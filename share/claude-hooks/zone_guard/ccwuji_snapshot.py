"""ccwuji_snapshot: start Wuji's snapshot of the lane's request or attempt folder the session works in, detached.

The Stop hook calls it on a ccwuji team so a turn's unsaved edits are kept in Wuji's snapshot refs. Claude Code gives
the Stop hook 15 s and the turn waits on it, while a snapshot of a big tree can take longer: so the run is started in
its own session with no pipes and never waited for; ccwuji-snapshot-run.py beside the hooks runs it and logs a
failure. A zone folder is skipped: Wuji refuses a snapshot there. Only a session's Stop runs it: no SubagentStop hook
is wired (v2/smoke/claude/settings.json), so a subagent's folder is kept by the snapshots its own `ccwuji save`,
`ccwuji absorb` and `ccwuji resolve` take.
Stdlib only.
"""
from pathlib import Path
import subprocess
import sys

from zone_guard.config import CCWUJI
from zone_guard.wuji_folder import wuji_folder

_RUNNER = Path(__file__).resolve().parent.parent / "ccwuji-snapshot-run.py"


def ccwuji_snapshot(cwd: str) -> None:
    """From cwd, walk up to the first folder holding `.git`; when it is this lane's Wuji request or attempt folder,
    start `ccwuji-snapshot-run.py <CCWUJI>` there, detached. Never raises and never waits: the Stop hook must not fail
    or stall on a snapshot."""
    try:
        folder = next((p for p in (Path(cwd), *Path(cwd).parents) if (p / ".git").exists()), None)
        if folder is None or wuji_folder(folder) not in ("request", "attempt"):
            return
        subprocess.Popen([sys.executable, str(_RUNNER), CCWUJI], cwd=folder, start_new_session=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:   # any failure: a snapshot never breaks the Stop hook
        return
