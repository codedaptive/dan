import datetime as dt
import os
import subprocess
import sys
import time

from ..team.constants import CT_HOME
from ..team.load_v1 import v1
from .cmd_down import cmd_down


def cmd_halt(team, rt, a):
    """Shut the team down and keep it down (Bob, 2026-11-04: one command for it): write team/HALTED, send every
    session /exit, answer Claude Code's "Background work is running" with "Exit and stop tasks", and after
    --grace seconds interrupt a session still mid-turn (Esc, then /exit). Waits up to --wait seconds and says
    who is left, then removes the build output of every zone folder (`make zone-clean`). `codeteam2 unhalt`
    undoes the halt."""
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
                rt.herdr.agent_send_keys(s.agent, "enter")
                print(f"{s.display}: background work stopped, exiting")
            elif obs[s.key][0] == "working" and time.time() - start > a.grace and s.key not in nudged:
                nudged.add(s.key)
                rt.herdr.agent_send_keys(s.agent, "esc")
                time.sleep(1)
                try:
                    rt.herdr.agent_prompt(s.agent, "/exit")
                except Exception:
                    pass
                print(f"{s.display}: interrupted mid-turn, exiting")
        time.sleep(5)


def _clean_build_output(team):
    """Run land's `make zone-clean` in each zone folder of the team: every lane's worktree and, under branch flow
    v5.5, each folder in zwt/. zone.mk's CLEAN_DIRS says which folders are build output, so v2 keeps no list."""
    folders = [v1.lane_wt(team.t, name, rec) for name, rec in team.team_json()["lanes"].items()]
    if v1.land_v55(team.t) and (team.t.root / "zwt").is_dir():
        folders += sorted(d for d in (team.t.root / "zwt").iterdir() if d.is_dir())
    env = dict(os.environ, MAKEFILES=str(CT_HOME / "zone" / "zone.mk"), CODETEAM_HOME=str(CT_HOME))
    for folder in folders:
        if not folder.is_dir():
            continue
        done = subprocess.run(["make", "--no-print-directory", "zone-clean"], cwd=folder, env=env,
                              capture_output=True)
        print(f"{team.product}: build output cleaned in {folder}" if done.returncode == 0
              else f"{team.product}: make zone-clean failed in {folder}")
