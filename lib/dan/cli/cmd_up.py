from dan.policy.start_resumes import start_resumes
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
    obs = rt.observe(ws)
    if team.halted():
        targets = []
        log(f"{team.product} is HALTED ({team.home / 'HALTED'}): no session starts and the loop types "
            f"nothing until that file is removed")
    elif a.loop_only:
        targets = []
    elif a.targets:
        targets = a.targets
    else:
        targets = [s.key for s in team.sessions() if s.kind == "staff" and not team.held(s.key)]
        for s in team.sessions():
            if s.kind == "staff" and team.held(s.key):
                log(f"{s.display}: held (team/held/{s.key}); not started")
    for name in targets:
        s = team.managed(name)
        if not s:
            raise SystemExit(f"unknown session {name}")
        if obs.get(s.key, ("absent",))[0] == "absent":
            up_start(ports.clock, rt, ws, s, st, resume=start_resumes(st.get(s.key, {}), {"resume": a.resume}))
        else:
            log(f"{s.display}: already running ({obs[s.key][0]})")
    if not a.no_loop:
        pane, new = rt.ensure_daemon_pane(ws)
        if new or not rt.loop_alive():
            rt.herdr.pane_run(pane, f"{CODETEAM2} run {team.manifest}")
            log(f"loop started in pane {pane}")
        else:
            log(f"loop running in pane {pane}")
