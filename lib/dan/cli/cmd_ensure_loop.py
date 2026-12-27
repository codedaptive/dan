from dan.model.team_session import team_session

from .logger import logger


def cmd_ensure_loop(ports, team, rt, a):
    if not ports.files.exists(team.dir / "up") or ports.files.exists(team.dir / "down") or team.halted():
        return
    log = logger(ports, team)
    session = team_session(team.product)
    if rt.hc_core.ensure(session):
        log(f"ensure-loop: hc session {session} was not running; started")
    term = rt.ensure_loop()
    if term:
        log(f"ensure-loop: the loop was not running; started in terminal {term.address}")
