from functools import partial

from dan.policy.start_resumes import start_resumes
from dan.scheduler.listed_seats import listed_seats
from dan.team.constants import CODETEAM2
from dan.team.up_start import up_start
from dan.timefmt.stamp import Stamp, stamp

from .logger import logger


def cmd_up(ports, team, rt, a):
    log = logger(ports, team)
    marker = team.dir / "up"
    if a.if_was_up and not ports.files.exists(marker):
        ports.out(f"{team.product}: was not up; left down")
        return
    ports.files.write_text(marker, stamp(ports.clock.now(), Stamp.NAIVE) + "\n")
    ports.files.remove(team.dir / "down", missing_ok=True)
    started = rt.herdr.ensure_server(str(team.dir / "herdr-server.log"))
    log(f"herdr session {team.herdr_session}: {'started' if started else 'running'}")
    team.render_roles()
    log(f"session folders approved: {team.approve_dirs(warn=log)}")
    ws = rt.workspace()
    log(f"workspace {team.product}: {ws}")
    st = team.load_state()
    seats = partial(listed_seats, rt.terminals, team)
    obs = seats(st)
    for name in _targets(team, a, log):
        s = team.managed(name)
        if not s:
            raise SystemExit(f"unknown session {name}")
        if obs[s.key][0] == "absent":
            up_start(ports.clock, rt, s, st, start_resumes(st.get(s.key, {}), {"resume": a.resume}), seats)
        else:
            log(f"{s.display}: already running ({obs[s.key][0]})")
    if not a.no_loop:
        pane, new = rt.ensure_daemon_pane(ws)
        if new or not rt.loop_alive():
            rt.herdr.pane_run(pane, f"{CODETEAM2} run {team.manifest}")
            log(f"loop started in pane {pane}")
        else:
            log(f"loop running in pane {pane}")


def _targets(team, a, log):
    if team.halted():
        log(f"{team.product} is HALTED ({team.home / 'HALTED'}): no session starts and the loop types "
            f"nothing until that file is removed")
        return []
    if a.loop_only:
        return []
    if a.targets:
        return a.targets
    targets = []
    for s in team.sessions():
        if s.kind != "staff":
            continue
        if team.held(s.key):
            log(f"{s.display}: held (team/held/{s.key}); not started")
        else:
            targets.append(s.key)
    return targets
