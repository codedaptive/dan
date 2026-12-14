from dan.timefmt.stamp import Stamp, stamp

from .config_path import config_path
from .ct2 import ct2
from .herdr_session_name import herdr_session_name
from .teams_here import teams_here


def cmd_board(ports, _):
    """Every team's sessions and mail, refreshed every 3 s. q or Esc closes."""
    teams = teams_here(ports)
    restore = ports.cbreak() if ports.is_tty() else (lambda: None)
    try:
        while True:
            out = [f"codeteam board · herdr session {herdr_session_name(ports)} · {stamp(ports.clock.now(), Stamp.SECOND)}   (q closes)\n"]
            if not teams:
                out.append(f"No teams for this herdr session. List them in {config_path(ports)}.")
            for mf, product, _ in teams:
                r = ct2(ports, "status", mf, capture=True)
                out.append((r.text() or r.error_text()).rstrip() + "\n")
            ports.out("\x1b[H\x1b[2J" + "\n".join(out) , flush=True)
            k = ports.wait_key(3) if ports.is_tty() else None
            if k in ("q", "Q", "\x1b"):
                return
            if not ports.is_tty():
                return
    finally:
        restore()
