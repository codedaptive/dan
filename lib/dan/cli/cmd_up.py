from functools import partial

from dan.manifest.tab import Tab
from dan.manifest.tab_of import tab_of
from dan.model.team_session import team_session
from dan.policy.start_resumes import start_resumes
from dan.scheduler.listed_seats import listed_seats
from dan.team.up_start import up_start
from dan.timefmt.stamp import Stamp, stamp

from .logger import logger


def cmd_up(ports, team, rt, a):
    marker = team.dir / "up"
    if a.if_was_up and (why := _left_down(ports.files, team, marker)):
        ports.out(why)
        return
    log = logger(ports, team)
    ports.files.write_text(marker, stamp(ports.clock.now(), Stamp.NAIVE) + "\n")
    ports.files.remove(team.dir / "down", missing_ok=True)
    session = team_session(team.product)
    started = rt.hc_core.ensure(session)
    log(f"hc session {session}: {'started' if started else 'running'}")
    team.render_roles()
    log(f"session folders approved: {team.approve_dirs(warn=log)}")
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
        term = rt.ensure_loop()
        log(f"loop started in terminal {term.address}" if term else "loop running")
    rt.name_tabs(_tabs_in_use(team, seats(team.load_state()), loop=not a.no_loop))


def _tabs_in_use(team, obs, *, loop: bool) -> list[str]:
    tabs = [tab_of(s, team.data.manifest) for s in team.sessions() if obs[s.key][0] != "absent"]
    return [*tabs, Tab.TEAM] if loop else tabs


def _left_down(files, team, marker) -> str | None:
    if not files.exists(marker):
        return f"{team.product}: was not up; left down"
    if files.exists(team.dir / "down"):
        return f"{team.product}: down; left down"
    if team.halted():
        return f"{team.product}: HALTED; left down"
    return None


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
