import os
import time
from pathlib import Path

from .. import plugin as _pkg
from .herdr_session_name import herdr_session_name
from .teams_here import teams_here


def _startup_line(log: Path, message: str) -> None:
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {' | '.join(message.splitlines())}"
    print(line, flush=True)
    try:
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def cmd_startup(_: object) -> int:
    """Try each local autostart team's up in order; print outcomes and return 1 if any failed."""
    teams = [(mf, product) for mf, product, auto in teams_here() if auto]
    state_dir = os.environ.get("HERDR_PLUGIN_STATE_DIR")
    log = Path(state_dir).expanduser() / "startup.log" if state_dir else Path.home() / ".local/state/codeteam2/plugin-startup.log"
    _startup_line(log, f"herdr session {herdr_session_name()}: {len(teams)} autostart teams")
    failed = False
    for mf, product in teams:
        try:
            # A team's up starts its staff one after another and runs to the end; startup waits for it, and herdr
            # puts no limit on a startup hook.
            # ct2 is looked up on the package: test_plugin_layer.py's startup tests patch codeteam2.plugin.ct2.
            r = _pkg.ct2("up", mf, "--resume", "--if-was-up", capture=True)
        except Exception as exc:
            failed = True
            _startup_line(log, f"{product}: failed: {exc}")
            continue
        tail = (r.stdout or r.stderr).strip()[-400:]
        if r.returncode != 0:
            failed = True
            _startup_line(log, f"{product}: failed (exit {r.returncode}): {tail}")
        else:
            _startup_line(log, f"{product}: ok: {tail}")
    return int(failed)
