"""codeteam2's entry point: parse the command line and run one command. The usage text is the package's docstring
(codeteam2/cli/__init__.py)."""
import argparse
import sys
from pathlib import Path

from .. import cli as _pkg
from ..herdr import HerdrError
from .cmd_await import cmd_await
from .cmd_compact_now import cmd_compact_now
from .cmd_down import cmd_down
from .cmd_drop import cmd_drop
from .cmd_ensure_loop import cmd_ensure_loop
from .cmd_halt import cmd_halt
from .cmd_launch import cmd_launch
from .cmd_lists import cmd_lists
from .cmd_restart_when_safe import cmd_restart_when_safe
from .cmd_run import cmd_run
from .cmd_say import cmd_say
from .cmd_sleep import cmd_sleep
from .cmd_status import cmd_status
from .cmd_tail import cmd_tail
from .cmd_unhalt import cmd_unhalt
from .cmd_up import cmd_up
from .cmd_watch import cmd_watch
from .logger import logger


def main(argv=None):
    if (sys.argv[1:] if argv is None else list(argv))[:1] == ["deck"]: from ..deck.app import main as deck; return deck((sys.argv[1:] if argv is None else list(argv))[1:])
    ap = argparse.ArgumentParser(prog="codeteam2", description=_pkg.__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def p(name):
        sp = sub.add_parser(name)
        sp.add_argument("manifest")
        return sp
    sp = p("up"); sp.add_argument("targets", nargs="*"); sp.add_argument("--no-loop", action="store_true")
    sp.add_argument("--resume", action="store_true", help="resume the staff sessions codeteam2 last ran")
    sp.add_argument("--loop-only", action="store_true",
                    help="start no session now: the loop starts each one when mail comes for it")
    sp.add_argument("--if-was-up", action="store_true",
                    help="only if the team was up (not taken down): the plugin's autostart after a restart")
    sp = p("run"); sp.add_argument("--once", action="store_true")
    sp = p("say")
    for x in ("channel", "sender", "type", "to"):
        sp.add_argument(x)
    sp.add_argument("text", nargs="+")
    sp.add_argument("--no-wake", action="store_true",
                    help="never start the target: this team's running session gets it now, a sleeping one holds it "
                         "until it runs; another team's is passed on to its say; link: and external assistants' "
                         "channels are refused")
    for name in ("watch", "await"):
        sp = p(name); sp.add_argument("name")
        if name == "await":
            sp.add_argument("feature", nargs="?", default=None)
        sp.add_argument("--now", action="store_true")
        sp.add_argument("--also", default=""); sp.add_argument("--timeout", default="")
    sp = p("launch"); sp.add_argument("targets", nargs="+"); sp.add_argument("--resume", action="store_true")
    sp.add_argument("--now", action="store_true")
    sp = p("sleep"); sp.add_argument("name"); sp.add_argument("--force", action="store_true")
    sp = p("restart-when-safe"); sp.add_argument("targets", nargs="+")
    p("status")
    sp = p("lists"); sp.add_argument("--milestones", action="store_true")
    sp = p("tail"); sp.add_argument("--lines", type=int, default=15)
    sp = p("compact-now"); sp.add_argument("name"); sp.add_argument("transcript", nargs="?", default="")
    sp = p("nudge"); sp.add_argument("name"); sp.add_argument("text", nargs="*")
    sp = p("down"); sp.add_argument("--close", action="store_true")
    sp = p("halt"); sp.add_argument("--wait", type=int, default=180); sp.add_argument("--grace", type=int, default=60)
    sp.add_argument("--reason", default="")
    sp = p("unhalt"); sp.add_argument("targets", nargs="*")
    p("ensure-loop")
    sp = p("drop"); sp.add_argument("ids", nargs="+"); sp.add_argument("--note", default="")
    a = ap.parse_args(argv)
    m = Path(a.manifest)
    if not m.exists() and not m.suffix:      # a team's name (codegraph) for teams/codegraph.toml
        named = Path(__file__).resolve().parents[3] / "teams" / f"{a.manifest}.toml"
        if named.exists():
            a.manifest = str(named)
    if a.cmd in ("say", "nudge"):
        # A bare team name with a teams/<name>.toml is already resolved to that path above. A team that lives on the
        # other machine (~/devlop/.codeteam-hosts.json) has the same command queued for that machine's forwarder,
        # and main stops here; see share/codeteam_mail_route.py.
        import importlib.util as _ilu
        from pathlib import Path as _P
        _tool = _P(__file__).resolve().parents[3]
        _spec = _ilu.spec_from_file_location("codeteam_mail_route", _tool / "share" / "codeteam_mail_route.py")
        _route = _ilu.module_from_spec(_spec); _spec.loader.exec_module(_route)
        if _route.route_away(a.manifest, str(_tool / "v2" / "bin" / "codeteam2"),
                             list(sys.argv[1:] if argv is None else argv)):
            return
    # Team and Runtime are looked up on the package at call time: test_cmd_await.py's run_cli patches codeteam2.cli.Team
    # and codeteam2.cli.Runtime, and test_deck_app.py's test_json_prints_the_collected_snapshot_before_any_team_is_built
    # patches codeteam2.cli.Team.
    team = _pkg.Team(a.manifest)
    rt = _pkg.Runtime(team, log=logger(team))
    if a.cmd == "nudge":     # v1's nudge: a NOTE that is delivered like any message
        a.channel, a.sender, a.type, a.to, a.text = "general", "codeteam", "NOTE", a.name, a.text or ["Carry on."]
        return cmd_say(team, rt, a)
    try:
        {"up": cmd_up, "run": cmd_run, "say": cmd_say, "watch": cmd_watch, "await": cmd_await,
         "launch": cmd_launch, "sleep": cmd_sleep, "restart-when-safe": cmd_restart_when_safe, "status": cmd_status, "lists": cmd_lists,
         "compact-now": cmd_compact_now, "tail": cmd_tail, "down": cmd_down, "ensure-loop": cmd_ensure_loop, "drop": cmd_drop,
         "halt": cmd_halt, "unhalt": cmd_unhalt}[a.cmd](team, rt, a)
    except HerdrError as e:
        sys.exit(f"herdr: {e}")
