from pathlib import Path

from dan.timefmt.stamp import Stamp, stamp

from .ct2 import ct2
from .herdr_session_name import herdr_session_name
from .teams_here import teams_here


def _startup_line(ports, log: Path, message: str) -> None:
    line = f"{stamp(ports.clock.now(), Stamp.LOG)} {' | '.join(message.splitlines())}"
    ports.out(line, flush=True)
    try:
        ports.files.ensure_folder(log.parent)
        ports.files.append(log, line + "\n")
    except OSError:
        pass


def cmd_startup(ports, _: object) -> int:
    """Try each local autostart team's up in order; print outcomes and return 1 if any failed."""
    teams = [(mf, product) for mf, product, auto in teams_here(ports) if auto]
    state_dir = ports.environ.get("HERDR_PLUGIN_STATE_DIR")
    log = ports.expand(state_dir) / "startup.log" if state_dir else ports.home / ".local/state/codeteam2/plugin-startup.log"
    _startup_line(ports, log, f"herdr session {herdr_session_name(ports)}: {len(teams)} autostart teams")
    failed = False
    for mf, product in teams:
        try:
            # A team's up starts its staff one after another and runs to the end; startup waits for it, and herdr
            # puts no limit on a startup hook.
            r = ct2(ports, "up", mf, "--resume", "--if-was-up", capture=True)
        except Exception as exc:
            failed = True
            _startup_line(ports, log, f"{product}: failed: {exc}")
            continue
        tail = (r.text() or r.error_text()).strip()[-400:]
        if r.returncode != 0:
            failed = True
            _startup_line(ports, log, f"{product}: failed (exit {r.returncode}): {tail}")
        else:
            _startup_line(ports, log, f"{product}: ok: {tail}")
    return int(failed)
