from functools import partial

from dan.policy.start_resumes import start_resumes
from dan.scheduler.listed_seats import listed_seats
from dan.team.up_start import up_start


def cmd_launch(ports, team, rt, a):
    """Staff start now, one at a time like up's (up_start): each waits for the one before to show its first turn,
    or START_STAGGER_S at most, and resumes like up (start_resumes: a recorded sid plus --resume or a pending
    agents_resume). A lane is started by the loop, so the lane cap holds: launch only asks
    for it (--now starts it regardless, in the same one-at-a-time way)."""
    if team.halted():
        raise SystemExit(f"{team.product} is HALTED ({team.home / 'HALTED'}): remove that file to start sessions")
    ports.files.remove(team.dir / "down", missing_ok=True)
    st = team.load_state()
    seats = partial(listed_seats, rt.terminals, team)
    obs = seats(st)
    for name in _targets(team, a.targets):
        s = team.managed(name)
        if not s:
            raise SystemExit(f"unknown session {name}")
        if obs[s.key][0] != "absent":
            ports.out(f"{s.display}: already running")
            continue
        if s.kind == "lane" and not a.now:
            team.update_state(s.key, {"wake_requested": ports.clock.now()})
            ports.out(f"{s.display}: asked for; the loop starts it within the lane cap ({team.cap})")
            continue
        up_start(ports.clock, rt, s, st, start_resumes(st.get(s.key, {}), {"resume": a.resume}), seats)


def _targets(team, targets):
    if targets == ["all"]:
        return [s.key for s in team.sessions()]
    if targets == ["lanes"]:
        return [s.key for s in team.sessions() if s.kind == "lane"]
    if targets == ["staff"]:
        return [s.key for s in team.sessions() if s.kind == "staff" and s.key != "orc" and not team.held(s.key)]
    return targets
