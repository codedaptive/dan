from dan.team.constants import CODETEAM2

from .logger import logger


def cmd_ensure_loop(ports, team, rt, a):
    """For cron (v1's wake calls it every minute for a team on v2): if the team is up, make sure herdr's
    server and the team's loop are running. After a reboot, starting the server needs Bob's login
    session (launchd's gui/<uid> domain); the plugin's startup hook tries to bring back configured
    autostart teams that were up, but an up can fail."""
    if not ports.files.exists(team.dir / "up") or ports.files.exists(team.dir / "down"):
        return
    log = logger(ports, team)
    if rt.herdr.ensure_server(str(team.dir / "herdr-server.log")):
        log(f"ensure-loop: herdr session {team.herdr_session} was not running; started")
        ports.clock.sleep(3)               # the plugin's startup hook may bring the loop back itself
    if rt.loop_alive():
        return
    ws = rt.workspace()
    pane, _ = rt.ensure_daemon_pane(ws)
    if not rt.loop_alive():
        rt.herdr.pane_run(pane, f"{CODETEAM2} run {team.manifest}")
        log(f"ensure-loop: the loop was not running; started in pane {pane}")
