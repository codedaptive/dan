from dan.model.team_session import team_session

from .logger import logger


def cmd_ensure_loop(ports, team, rt, a):
    """For cron (v1's wake calls it every minute for a team on v2): if the team is up, make sure the team's
    hc core and its loop are running."""
    if not ports.files.exists(team.dir / "up") or ports.files.exists(team.dir / "down"):
        return
    log = logger(ports, team)
    session = team_session(team.product)
    if rt.hc_core.ensure(session):
        log(f"ensure-loop: hc session {session} was not running; started")
    term = rt.ensure_loop()
    if term:
        log(f"ensure-loop: the loop was not running; started in terminal {term.address}")
