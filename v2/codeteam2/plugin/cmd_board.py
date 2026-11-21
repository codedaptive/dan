import sys
import time

from .cbreak import cbreak
from .config_path import config_path
from .ct2 import ct2
from .herdr_session_name import herdr_session_name
from .teams_here import teams_here
from .wait_key import wait_key


def cmd_board(_):
    """Every team's sessions and mail, refreshed every 3 s. q or Esc closes."""
    teams = teams_here()
    restore = cbreak() if sys.stdin.isatty() else (lambda: None)
    try:
        while True:
            out = [f"codeteam board · herdr session {herdr_session_name()} · {time.strftime('%H:%M:%S')}   (q closes)\n"]
            if not teams:
                out.append(f"No teams for this herdr session. List them in {config_path()}.")
            for mf, product, _ in teams:
                r = ct2("status", mf, capture=True)
                out.append((r.stdout or r.stderr).rstrip() + "\n")
            sys.stdout.write("\x1b[H\x1b[2J" + "\n".join(out) + "\n")
            sys.stdout.flush()
            k = wait_key(3) if sys.stdin.isatty() else None
            if k in ("q", "Q", "\x1b"):
                return
            if not sys.stdin.isatty():
                return
    finally:
        restore()
