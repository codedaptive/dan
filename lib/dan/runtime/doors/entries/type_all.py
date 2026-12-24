"""codeteam-type-all: type one command into every running codeteam session (Bob, 2026-11-04).

    codeteam-type-all "/mcp reconnect codegraph"            every team that is up and not HALTED
    codeteam-type-all --teams moot,tessera "/mcp reconnect codegraph"
    codeteam-type-all --wait 30 "..."                        keep trying busy sessions for up to 30 min (default 20)
    codeteam-type-all --dry-run "..."                        say who would get it (or an Esc), or that the identity
                                                             check would refuse them; send nothing

Made for CodeGraph installs: a running session's codegraph helper keeps the old version until it reconnects, and
`/mcp reconnect codegraph` (checked on a scratch session: "Successfully reconnected to codegraph") does that without
restarting the session. Subagents share their session's MCP connection, so the standing sessions are all of them.

A session gets the command only when its own turn has ended (herdr idle or done, or working only because of a
background agent: v2's between-turns test), its input box is empty, and it isn't on a dialog. A busy session is
tried again every 20 s until --wait runs out; whoever is left is listed. Each session gets it once.

A session on Claude's "Background work is running" question after an /exit gets Esc (Stay) and the command on a
later pass. Esc is sent again each pass while the question shows. type-all writes none of the loop's state, so no
10-minute hold follows. A session whose stop the loop is still answering is left to it, and so is one whose forced
stop (stop_reason "asked") it has answered, which it may have left for a person.

Each line and Esc first goes through the loop's identity check and is refused, with a printed line, for a session
whose herdr pid and birth do not equal its recorded identity, or that has none. A refused session is not tried again
in this run and is listed among those not reached. A dry run makes the same check on each session that would get the
line and prints "would not type into" for one it would refuse.
"""
import argparse
import sys
import time
from pathlib import Path
from types import SimpleNamespace

from dan.screen import reader as screen_mod         # noqa: E402
from dan.model.errors import HerdrError
from dan.model.scheduler import READY
from dan.scheduler.identity_refused import identity_refused  # noqa: E402

from dan.program.session import runtime_ports
from dan.runtime.type_all import TypeAll


class _TypeCommand(TypeAll):
    @property
    def Team(self):
        from codeteam2.program import open_team
        return open_team

    @property
    def identity_refused(self):
        return identity_refused


def type_all(root: Path, argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="codeteam-type-all", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command")
    ap.add_argument("--teams", default="")
    ap.add_argument("--wait", type=float, default=20, help="minutes to keep trying busy sessions")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--idle-only", action="store_true",
                    help="skip sessions with background agents running (for commands that relaunch, like /tui)")
    a = ap.parse_args(argv)
    from codeteam2.program import open_runtime as Runtime
    commands = _TypeCommand(runtime_ports())
    commands.HOME = root
    names = {x.strip() for x in a.teams.split(",") if x.strip()}
    teams = commands.team_list(names)
    if not teams:
        sys.exit("no team is up (or every one named is down or HALTED)")
    done, refused, todo = set(), {}, None
    deadline = time.time() + a.wait * 60
    while True:
        left = []
        for t in teams:
            rt = Runtime(t, log=print)
            ws = rt.workspace(create=False)
            if not ws:
                continue
            obs = rt.observe(ws)
            st = t.load_state()
            for s in t.sessions():
                key = (t.product, s.key)
                status = obs.get(s.key, ("absent",))[0]
                if status == "absent" or key in done or key in refused:
                    continue
                rec = st.get(s.key, {})
                ready = status in READY or (not a.idle_only and status == "working"
                                            and rt.between_turns(s.key, dict(rec), time.time()))
                text = rt.screen(s)
                if text and screen_mod.exit_dialog(text):
                    entry, final = commands.answer_exit_dialog(rt, t, s, rec, a.dry_run)
                    if final:
                        refused[key] = entry
                    else:
                        left.append(entry)
                    continue
                hold = text and (screen_mod.agent_view(text) or screen_mod.draft(text))
                if not ready or hold:
                    left.append(f"{t.product}/{s.display} ({status})")
                    continue
                if a.dry_run:
                    if owner := identity_refused(SimpleNamespace(herdr=rt.herdr, clock=rt.clock, log=lambda _line: None), s,
                                                 dict(rec), "type-all"):
                        print(f"would not type into {t.product}/{s.display}: {owner}")
                        continue
                    print(f"would type into {t.product}/{s.display}")
                    done.add(key)
                    continue
                if owner := identity_refused(rt, s, dict(rec), "type-all"):
                    refused[key] = f"{t.product}/{s.display} (refused: {owner})"
                    continue
                try:
                    rt.herdr.agent_prompt(s.agent, a.command)
                    done.add(key)
                    print(f"typed into {t.product}/{s.display}")
                except HerdrError as e:
                    left.append(f"{t.product}/{s.display} (refused: {e})")
        if a.dry_run or not left or time.time() >= deadline:
            break
        if left != todo:
            print(f"waiting on {len(left)} busy session(s): {', '.join(left)}")
            todo = left
        time.sleep(20)
    left += refused.values()
    print(f"done: {len(done)} session(s)" + (f"; not reached: {', '.join(left)}" if left else ""))
    return 1 if left and not a.dry_run else 0
