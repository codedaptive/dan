import datetime as dt
import sys
import time

from .cmd_down import cmd_down


def cmd_halt(team, rt, a):
    """Shut the team down and keep it down (Bob, 2026-11-04: one command for it): write team/HALTED, send every
    session /exit, answer Claude Code's "Background work is running" with "Exit and stop tasks", and after
    --grace seconds interrupt a session still mid-turn (Esc, then /exit). Waits up to --wait seconds and says
    who is left. `codeteam2 unhalt` undoes it."""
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
            return
        if time.time() - start > a.wait:
            print(f"{team.product}: still running after {a.wait} s: "
                  + ", ".join(f"{s.display} ({obs[s.key][0]})" for s in left))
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
