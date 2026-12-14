import copy
import datetime as dt
import importlib.util
import os
import subprocess
import sys
import time

from ..own_work_tree import own_work_tree
from ..scheduler.identity_refused import identity_refused
from dan.team.constants import CT_HOME
from codeteam2.program import v1
from .cmd_down import cmd_down


def _load_zone_folders():
    # Loaded by path: zone_folders.py is land's file in bin/land_v55, not a package v2 imports.
    spec = importlib.util.spec_from_file_location("land_v55_zone_folders",
                                                  CT_HOME / "bin" / "land_v55" / "zone_folders.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.zone_folders


def cmd_halt(team, rt, a):
    """Shut the team down and keep it down (Bob, 2026-11-04: one command for it): write team/HALTED, send every
    session /exit, answer Claude Code's "Background work is running" with "Exit and stop tasks", and after
    --grace seconds interrupt a session still mid-turn (Esc, then /exit). Every one of those keys goes only to a
    session whose process is the one its start recorded (identity_refused); to any other, none, and its record
    names the unknown owner. Waits up to --wait seconds and says who is left, then removes the build output (`make zone-clean`) of each zone folder no process is working in.
    cmd_down saves its forced stops, so the loop may answer the same question too, by its stop_reason "asked":
    both answer "Exit and stop tasks".
    `codeteam2 unhalt` undoes the halt."""
    from types import SimpleNamespace
    halted = team.t.home / "HALTED"
    halted.write_text(a.reason or f"Halted by Bob {dt.datetime.now():%Y-%m-%d %H:%M} (codeteam2 halt). "
                      "Remove this file, or run codeteam2 unhalt, to let the team start again.\n")
    print(f"{team.product}: HALTED ({halted})")
    cmd_down(team, rt, SimpleNamespace(close=False))
    start, nudged = time.time(), set()
    while True:
        ws = rt.workspace(create=False)
        obs = rt.observe(ws) if ws else {}
        left = [s for s in team.sessions() if obs.get(s.key, ("absent",))[0] != "absent"]
        if not left:
            print(f"{team.product}: every session has exited")
            _clean_build_output(team)
            return
        if time.time() - start > a.wait:
            print(f"{team.product}: still running after {a.wait} s: "
                  + ", ".join(f"{s.display} ({obs[s.key][0]})" for s in left))
            _clean_build_output(team)
            sys.exit(1)
        for s in left:
            try:
                screen = rt.herdr.agent_read(s.agent, lines=15)
            except Exception:
                screen = ""
            if "Exit and stop tasks" in screen:
                if _owned(team, rt, s, "not answered"):
                    rt.herdr.agent_send_keys(s.agent, "enter")
                    print(f"{s.display}: background work stopped, exiting")
            elif obs[s.key][0] == "working" and time.time() - start > a.grace and s.key not in nudged:
                nudged.add(s.key)
                if _owned(team, rt, s, "not interrupted"):
                    _interrupt(rt, s)
        time.sleep(5)


def _owned(team, rt, s, refused):
    """True when s's process is the one its start recorded (identity_refused). Otherwise no key may go to it:
    the record, now naming the unknown owner, is saved, "<display>: <unknown owner>; <refused>" is printed,
    and False."""
    st = team.load_state()
    base = copy.deepcopy(st)
    owner = identity_refused(rt, s, st.setdefault(s.key, {}))
    if not owner:
        return True
    team.save_state(st, base)
    print(f"{s.display}: {owner}; {refused}")
    return False


def _interrupt(rt, s):
    """Esc, then /exit, to a session still mid-turn."""
    rt.herdr.agent_send_keys(s.agent, "esc")
    time.sleep(1)
    try:
        rt.herdr.agent_prompt(s.agent, "/exit")
    except Exception:
        pass
    print(f"{s.display}: interrupted mid-turn, exiting")


def _clean_build_output(team):
    """Run land's `make zone-clean` in each zone folder of the team: each lane's standing worktree and, under
    branch flow v5.5, each folder in zwt/. zone.mk's CLEAN_DIRS says which folders are build output, so v2 keeps
    no list. A folder that is not its own git work tree is skipped, and so is one a process is working in (the
    sweep's check), since the timeout exit gets here with sessions still running."""
    zone_folders = _load_zone_folders()
    folders = zone_folders(v1, team.t, team.team_json()["lanes"])
    env = dict(os.environ, MAKEFILES=str(CT_HOME / "zone" / "zone.mk"), CODETEAM_HOME=str(CT_HOME))
    for folder in folders:
        if not own_work_tree(folder):
            continue
        if v1._someone_inside(folder):
            print(f"{team.product}: left build output in {folder} (a process is working there)")
            continue
        done = subprocess.run(["make", "--no-print-directory", "zone-clean"], cwd=folder, env=env,
                              capture_output=True)
        print(f"{team.product}: build output cleaned in {folder}" if done.returncode == 0
              else f"{team.product}: make zone-clean failed in {folder}")

