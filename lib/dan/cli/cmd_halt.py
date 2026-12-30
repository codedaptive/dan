import copy
import datetime as dt

from dan.paths.env_name import env_name
from dan.scheduler.identity_refused import identity_refused
from dan.scheduler.runtime_seat_keys import pane_due, pane_retry_at
from dan.scheduler.screen_for_seat import screen_for_seat
from dan.scheduler.trust_prompt_held import trust_prompt_held
from dan.team.constants import CT_HOME
from dan.team.own_work_tree import own_work_tree

from .cmd_down import cmd_down


def cmd_halt(ports, team, rt, a):
    """Shut the team down and keep it down (Bob, 2026-11-04: one command for it): write team/HALTED, send every
    session /exit, answer Claude Code's "Background work is running" with "Exit and stop tasks", and after
    --grace seconds interrupt a session still mid-turn (Esc, then /exit). Every one of those keys goes only to a
    session whose process is the one its start recorded (identity_refused); to any other, none, and its record
    names the unknown owner. Waits up to --wait seconds and says who is left, then removes the build output (`make zone-clean`, without waiting for the zone's ZIT lock) of each zone folder no process is working in, and names each folder whose lock was held as skipped.
    cmd_down saves its forced stops, so the loop may answer the same question too, by its stop_reason "asked":
    both answer "Exit and stop tasks".
    `codeteam2 unhalt` undoes the halt."""
    from types import SimpleNamespace
    halted = team.home / "HALTED"
    ports.files.write_text(halted, a.reason or f"Halted by Bob {dt.datetime.fromtimestamp(ports.clock.now()):%Y-%m-%d %H:%M} (codeteam2 halt). "
                      "Remove this file, or run codeteam2 unhalt, to let the team start again.\n")
    ports.out(f"{team.product}: HALTED ({halted})")
    st = team.load_state()
    refused_before = {s.key: pane_retry_at(st.get(s.key, {})) for s in team.sessions()}
    cmd_down(ports, team, rt, SimpleNamespace(close=False))
    start, nudged, answered, reported = ports.clock.now(), set(), set(), set()
    while True:
        ws = rt.workspace(create=False)
        obs = rt.observe(ws) if ws else {}
        left = [s for s in team.sessions() if obs.get(s.key, ("absent",))[0] != "absent"]
        if not left:
            ports.out(f"{team.product}: every session has exited")
            _clean_build_output(ports, team)
            return
        if ports.clock.now() - start > a.wait:
            ports.out(f"{team.product}: still running after {a.wait} s: "
                  + ", ".join(f"{s.display} ({obs[s.key][0]})" for s in left))
            _clean_build_output(ports, team)
            raise SystemExit(1)
        for s in left:
            if not _trust_held(ports, team, rt, s, reported):
                overdue = obs[s.key][0] == "working" and ports.clock.now() - start > a.grace
                _nudge(ports, team, rt, s, overdue, nudged, answered, refused_before[s.key])
        ports.clock.sleep(5)


def _trust_held(ports, team, rt, s, reported):
    if getattr(screen_for_seat(rt, s), "trust_prompt", None) is None:
        return False
    held = _on_record(team, s, lambda rec: trust_prompt_held(rt, s, rec, lambda: rt.screen(s)))
    if held and s.key not in reported:
        reported.add(s.key)
        ports.out(f"{s.display}: Codex trust prompt on its screen; no key sent, not halted")
    return held


def _nudge(ports, team, rt, s, overdue, nudged, answered, refused_before):
    """One poll's keys to s. A first send may precede an older refusal's deadline; once a send of this halt, cmd_down's
    included, is refused, every later one waits for the deadline."""
    try:
        screen = rt.herdr.agent_read(s.agent, lines=15)
    except Exception:
        screen = ""
    unrefused = _on_record(team, s, lambda rec: pane_retry_at(rec) <= refused_before)
    if "Exit and stop tasks" in screen:
        if _owned(ports, team, rt, s, "not answered"):
            if _send(team, rt, s, "enter", explicit=unrefused and s.key not in answered):
                ports.out(f"{s.display}: background work stopped, exiting")
            answered.add(s.key)
    elif overdue and s.key not in nudged and (unrefused or _on_record(team, s, lambda rec: pane_due(rt, rec))):
        nudged.add(s.key)
        if _owned(ports, team, rt, s, "not interrupted"):
            _interrupt(ports, team, rt, s)
    else:
        _on_record(team, s, lambda rec: rt.retry_exit(s, rec))


def _owned(ports, team, rt, s, refused):
    """True when s's process is the one its start recorded (identity_refused). Otherwise no key may go to it:
    the record, now naming the unknown owner, is saved, "<display>: <unknown owner>; <refused>" is printed,
    and False."""
    owner = _on_record(team, s, lambda rec: identity_refused(rt, s, rec))
    if not owner:
        return True
    ports.out(f"{s.display}: {owner}; {refused}")
    return False


def _on_record(team, s, act):
    """act's answer for s's saved record, after saving what it changed."""
    st = team.load_state()
    base = copy.deepcopy(st)
    rec = st.setdefault(s.key, {})
    result = act(rec)
    if rec != base.get(s.key, {}):
        team.save_state(st, base)
    return result


def _send(team, rt, s, *keys, line=None, explicit=True):
    return _on_record(team, s, lambda rec: rt.seat_keys(s, rec, *keys, line=line, explicit=explicit))


def _interrupt(ports, team, rt, s):
    """Esc, then /exit, to a session still mid-turn; neither when a person's unsent text is in its input box."""
    if _on_record(team, s, lambda rec: rt.draft_held(s, rec)):
        ports.out(f"{s.display}: unsent text in its input box; not interrupted")
        return
    if not _send(team, rt, s, "esc"):
        return
    ports.clock.sleep(1)
    try:
        if not _send(team, rt, s, line="/exit"):
            return
    except Exception:
        pass
    ports.out(f"{s.display}: interrupted mid-turn, exiting")


def _clean_build_output(ports, team):
    """Run land's `make zone-clean` with ZONE_CLEAN_NO_WAIT=1 in each zone folder of the team: each lane's
    standing worktree and, under branch flow v5.5, each folder in zwt/. zone.mk's CLEAN_DIRS says which folders
    are build output, so v2 keeps no list. A folder that is not its own git work tree is skipped, and so is one a
    process is working in (the sweep's check), since the timeout exit gets here with sessions still running.
    A run whose output has a line starting "zone-clean: held by " found the zone's ZIT lock held: the folder is
    reported skipped with that line. Any other non-zero exit is reported failed."""
    folders = ports.zone_folders(team, team.team_json()["lanes"])
    env = dict(ports.env, MAKEFILES=str(CT_HOME / "zone" / "zone.mk"))
    env[env_name("CODETEAM_HOME")] = str(CT_HOME)
    env[env_name("ZONE_CLEAN_NO_WAIT")] = "1"
    for folder in folders:
        if not own_work_tree(ports.git, ports.files, folder):
            continue
        if ports.someone_inside(folder):
            ports.out(f"{team.product}: left build output in {folder} (a process is working there)")
            continue
        done = ports.proc.run(["make", "--no-print-directory", "zone-clean"], cwd=str(folder), env=env, stdin=None)
        held = next((line for line in done.text().splitlines() if line.startswith("zone-clean: held by ")), None)
        if done.returncode == 0:
            ports.out(f"{team.product}: build output cleaned in {folder}")
        elif held:
            ports.out(f"{team.product}: zone-clean skipped in {folder} ({held})")
        else:
            ports.out(f"{team.product}: make zone-clean failed in {folder}")
