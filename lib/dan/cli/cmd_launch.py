from dan.policy.start_resumes import start_resumes
from dan.team.up_start import up_start


def cmd_launch(ports, team, rt, a):
    """Staff start now, one at a time like up's (up_start): each waits for the one before to show its first turn,
    or START_STAGGER_S at most, and resumes like up (start_resumes: a recorded sid plus --resume or a pending
    agents_resume). A lane is started by the loop, so the lane cap holds: launch only asks
    for it (--now starts it regardless, in the same one-at-a-time way)."""
    if team.halted():
        raise SystemExit(f"{team.product} is HALTED ({team.home / 'HALTED'}): remove that file to start sessions")
    ports.files.remove(team.dir / "down", missing_ok=True)     # launching means the team is in use again
    st = team.load_state()
    ws = rt.workspace()
    obs = rt.observe(ws)
    names = [s.key for s in team.sessions()] if a.targets in (["all"], ["lanes"]) else a.targets
    if a.targets == ["lanes"]:
        names = [s.key for s in team.sessions() if s.kind == "lane"]
    if a.targets == ["staff"]:          # v1's `launch staff` (the orchestrator's role file uses it)
        names = [s.key for s in team.sessions() if s.kind == "staff" and s.key != "orc" and not team.held(s.key)]
    for name in names:
        s = team.session(name)
        if not s:
            raise SystemExit(f"unknown session {name}")
        if obs.get(s.key, ("absent",))[0] != "absent":
            ports.out(f"{s.display}: already running")
            continue
        if s.kind == "lane" and not a.now:
            team.update_state(s.key, {"wake_requested": ports.clock.now()})
            ports.out(f"{s.display}: asked for; the loop starts it within the lane cap ({team.cap})")
            continue
        up_start(ports.clock, rt, ws, s, st, resume=start_resumes(st.get(s.key, {}), {"resume": a.resume}))
