from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from dan.runtime.api_resume.backup_sweep import cmd_backup_sweep
from dan.runtime.api_resume.branches import cmd_branch_audit
from dan.runtime.api_resume.builds import sweep_builds_and_units
from dan.runtime.api_resume.resume import cmd_compact_now
from dan.runtime.api_resume.settings import CRON_JOBS
from dan.runtime.api_resume.sweep import cmd_sweep, cmd_sweep_branches
from dan.runtime.api_resume.wake import cmd_wake, run_elsewhere
from dan.runtime.doors.cmd_decide import cmd_decide
from dan.runtime.doors.cmd_install_tool import cmd_install_tool
from dan.runtime.doors.cmd_milestone import cmd_milestone
from dan.runtime.doors.accept import (
    cmd_accept,
    cmd_remove_worktree,
    cmd_sweep_accepted,
)
from dan.runtime.doors.features import (
    cmd_approve,
    cmd_backup,
    cmd_retire,
    cmd_squash,
    cmd_unit,
)
from dan.runtime.doors.integration import cmd_discard, cmd_integrate, cmd_promote
from dan.runtime.doors.push import cmd_pull_down, cmd_push_up
from dan.runtime.doors.ready import cmd_ready, cmd_register
from dan.runtime.guides import cmd_link_guides
from dan.runtime.init.create import cmd_init

from .resources import Resources


class Commands(Resources):
    # Over 150 lines: parse builds codeteam's whole argparse parser in one function, as
    # scripts/interface/command_items.py reads a parser statement by statement within one file.

    @staticmethod
    def parse(usage, argv):
        ap = argparse.ArgumentParser(
            prog="codeteam", description=usage, formatter_class=argparse.RawDescriptionHelpFormatter
        )
        sub = ap.add_subparsers(dest="cmd", required=True)

        def p(name, *extra, manifest_help=None, **kw):
            sp = sub.add_parser(name, **kw)
            sp.add_argument("manifest", help=manifest_help)
            return sp

        sp = p(
            "init",
            manifest_help="the team's manifest file",
            description=(
                "Set a team up from its manifest: the chosen lanes' worktrees, the branch line, session folders, "
                "roles and trusted launch folders. Choose the lanes with --lanes A,B or --all-lanes."
            ),
        )
        sp.add_argument(
            "--lanes",
            default="",
            help="lanes to set up, as A,B, instead of --all-lanes; with neither, "
            "the manifest's pilot list (init exits asking for lanes if it has none and the repo has some)",
        )
        sp.add_argument("--all-lanes", action="store_true", help="set up every lane found in the repo")
        sp.add_argument("--dry-run", action="store_true", help="print what init would do, and change nothing")
        sp = p("launch")
        sp.add_argument("targets", nargs="*")
        sp.add_argument("--dry-run", action="store_true")
        sp.add_argument("--here", action="store_true", help="run one session in this window")
        sp.add_argument("--resume", action="store_true", help="resume the old history instead of starting fresh")
        p("status")
        p("trust")
        p("link-guides")
        p("roles")
        p("sync-lanes")
        sp = p("rotate")
        sp.add_argument("--hours", type=float, default=24)
        sp = p("watch")
        sp.add_argument("name")
        sp.add_argument("--timeout", type=int, default=0)
        sp.add_argument("--from-start", action="store_true")
        sp.add_argument("--now", action="store_true", help="print whatever is waiting and exit")
        sp.add_argument(
            "--also", action="append", default=[], help="also wake on General lines containing this text (repeatable)"
        )
        sp = p("repin")
        sp.add_argument("pin")
        sp.add_argument("--ref", default="")
        sp = p("sleep")
        sp.add_argument("name")
        sp.add_argument("--force", action="store_true")
        p("branch-audit")
        sp = p("compact-now")
        sp.add_argument("session")
        sp.add_argument("transcript", nargs="?", default="")
        sp = p("patrol")
        sp.add_argument("--dry-run", action="store_true")
        sp = p("sweep-accepted")
        sp.add_argument("--lane", default="")
        sp.add_argument("--dry-run", action="store_true")
        sp = p("teardown")
        sp.add_argument("--dry-run", action="store_true")
        sp = p("say")
        for a in ("channel", "sender", "type", "to"):
            sp.add_argument(a)
        sp.add_argument("text", nargs="+")
        sp = p("unit")
        sp.add_argument("lane")
        sp.add_argument("feature")
        sp = p("squash")
        sp.add_argument("lane")
        sp.add_argument("feature")
        sp.add_argument("-m", "--message", required=True)
        sp = p("push-up")
        sp.add_argument("lane")
        sp.add_argument("-f", "--feature", required=True)
        sp.add_argument("-m", "--message", required=True)
        sp.add_argument(
            "--untested",
            default="",
            help="push without a test record; the reason goes in the commit as Untested:. It does not skip the walls check",
        )
        sp = p("pull-down")
        sp.add_argument("lane")
        sp.add_argument("-f", "--feature", default="")
        sp = p("backup")
        sp.add_argument("lane")
        sp.add_argument("-f", "--feature", default="")
        p("nudge")
        p("tick")
        sp = p("wake")
        sp.add_argument("--plan", action="store_true", help="print what wake would do, and do nothing")
        p("sweep").add_argument("--dry-run", action="store_true")
        p("sweep-branches").add_argument("--dry-run", action="store_true")
        p("backup-sweep").add_argument("--dry-run", action="store_true")
        sp = p("procreg")
        sp.add_argument("name")
        sp.add_argument("--parent", type=int, required=True)
        sp = p("await")
        sp.add_argument("lane")
        sp.add_argument("feature")
        sp = p("register")
        sp.add_argument("-f", "--feature", default="")
        sp.add_argument("--lane", default="")
        sp.add_argument("commits", nargs="*")
        sp = p("ready")
        sp.add_argument("name")
        sp.add_argument("step", choices=["integrate", "promote"])
        sp.add_argument("features", nargs="+")
        sp = p("integrate")
        sp.add_argument("-m", "--message", required=True)
        sp.add_argument(
            "--picks",
            default="",
            help="file of exchange commits to take, one per line; "
            "a named feature with commits left over stays on exchange for a later set (R-291)",
        )
        sp.add_argument("features", nargs="+")
        sp = p("promote")
        sp.add_argument("-m", "--message", required=True)
        p("discard")
        sp = p("approve")
        sp.add_argument("feature")
        sp = p("retire")
        sp.add_argument("lane")
        sp.add_argument("feature")
        sp = p("accept")
        sp.add_argument("lane")
        sp.add_argument("branch")
        sp.add_argument("-f", "--feature", required=True)
        sp.add_argument("-m", "--message", required=True)
        sp.add_argument("--body", default="")
        sp.add_argument("--staged", action="store_true", help="the squash is already staged")
        sp = p("remove-worktree")
        sp.add_argument("lane")
        sp.add_argument("branch")
        sp.add_argument(
            "--superseded-by",
            default="",
            help="a commit on the lane that carries this lead's work in a later "
            "lead's squash (WB1): the branch goes, here and on GitHub",
        )
        sp = p("snapshot")
        sp.add_argument("lane")
        sp.add_argument("ref")
        sp.add_argument("--name", default="")
        sp = p("drop")
        sp.add_argument("lane")
        sp.add_argument("name")
        sp = p("seat-files")
        sp.add_argument("seats", nargs="*")
        sp = p("plan-check")
        sp.add_argument("wo")
        sp = p("decide")
        sp.add_argument("subject", nargs="?")
        sp.add_argument("text", nargs="*")
        sp.add_argument("--list", action="store_true", help="list decisions filed for SUBJECT")
        p("milestone").add_argument("text", nargs="+")
        sp = sub.add_parser("preflight-lookup")
        sp.add_argument("files", nargs="*")
        sp.add_argument("-p", "--worktree", default=".")
        sp = sub.add_parser("install-tool")
        sp.add_argument("tool", choices=["ccting", "cctao", "ccwuji", "ccjin"])
        sp.add_argument("build")

        return ap.parse_args(argv)

    def main(self, a=None):
        from .lane_sync import sync_lanes_command

        if a is None:
            a = self.parse(self.usage, self.ports.arguments())
        if a.cmd == "preflight-lookup":
            sys.exit(self.preflight_lookup_cli(a.worktree, a.files))
        if a.cmd == "install-tool":
            sys.exit(
                cmd_install_tool(
                    self.ports.files,
                    self.ports.proc,
                    Path(self.ports.files.expanduser("~")),
                    a.tool,
                    Path(a.build),
                    self.ports.stdout(),
                )
            )
        t = self.Team(a.manifest)
        # A team another checkout's tools run, seen through a copy of its manifest here: no cron job of this checkout acts
        # on it, not even a dry run, which would answer by this checkout's rules. Wake runs every minute: silent.
        if a.cmd in CRON_JOBS:
            other = run_elsewhere(self.ports, t)
            if other:
                if a.cmd != "wake":
                    print(
                        f"{t.product} is run from {other} by that checkout's tools: this checkout's {a.cmd} stands "
                        f"aside (D458)",
                        file=self.ports.stdout(),
                    )
                return
        # A HALTED file beside the registry stops every cron job for the team, not only wake
        # (2026-10-23): sweep removes worktrees and branches, patrol and tick post and type.
        if (
            a.cmd in CRON_JOBS
            and not getattr(a, "dry_run", False)
            and self.ports.files.exists(self.registry_file(t).parent / "HALTED")
        ):
            if a.cmd == "sweep":
                # A halted team's idle build output still goes (2026-11-05: halting tessera would have kept 220 GB);
                # nothing else of the sweep runs: no worktree or branch is removed while it is halted.
                sweep_builds_and_units(self, t, self.load_team(t), False, builds_only=True)
            return  # a halted team: no cron job acts (a --dry-run only reads, so it still runs)
        # A team running on codeteam v2 has its runtime in herdr: `codeteam2 up` writes team/v2/up and
        # `codeteam2 down` removes it. v1's runtime jobs leave that team alone; its process jobs (sweep,
        # rotate) still run (2026-10-25, team-forge moving to v2).
        if self.ports.files.exists(t.home / "v2" / "up"):
            if a.cmd == "wake":
                if getattr(a, "plan", False):
                    print(
                        f"{t.product} runs on codeteam v2: v1's wake stands aside (cron runs codeteam2 ensure-loop)",
                        file=self.ports.stdout(),
                    )
                    return
                # cron's minute: keep the team's herdr server and v2 loop running (after a crash or a reboot).
                self.ports.run(
                    [self.ports.python, str(self.TOOL_DIR / "v2" / "bin" / "codeteam2"), "ensure-loop", t.manifest]
                )
                return
            if a.cmd in ("tick", "patrol"):
                return
            if a.cmd in ("launch", "sleep"):
                sys.exit(
                    f"{t.product} runs on codeteam v2 (herdr): use {self.TOOL_DIR / 'v2' / 'bin' / 'codeteam2'} "
                    f"{a.cmd} {t.manifest}"
                )
        operation = {
            "accept": cmd_accept,
            "approve": cmd_approve,
            "backup": cmd_backup,
            "branch-audit": cmd_branch_audit,
            "compact-now": cmd_compact_now,
            "decide": cmd_decide,
            "discard": cmd_discard,
            "init": cmd_init,
            "integrate": cmd_integrate,
            "link-guides": cmd_link_guides,
            "milestone": cmd_milestone,
            "promote": cmd_promote,
            "pull-down": cmd_pull_down,
            "push-up": cmd_push_up,
            "ready": cmd_ready,
            "register": cmd_register,
            "remove-worktree": cmd_remove_worktree,
            "retire": cmd_retire,
            "squash": cmd_squash,
            "sweep": cmd_sweep,
            "sweep-accepted": cmd_sweep_accepted,
            "sweep-branches": cmd_sweep_branches,
            "backup-sweep": cmd_backup_sweep,
            "unit": cmd_unit,
            "wake": cmd_wake,
        }.get(a.cmd)
        if operation:
            rc = operation(self, t, a)
            if a.cmd == "branch-audit":
                sys.exit(rc)
            return
        {
            "launch": self.cmd_launch,
            "status": self.cmd_status,
            "say": self.cmd_say,
            "teardown": self.cmd_teardown,
            "snapshot": self.cmd_snapshot,
            "drop": self.cmd_drop,
            "sleep": self.cmd_sleep,
            "repin": self.cmd_repin,
            "trust": self.cmd_trust,
            "watch": self.cmd_watch,
            "roles": self.cmd_roles,
            "rotate": self.cmd_rotate,
            "sync-lanes": lambda t, a: sync_lanes_command(
                t, a.manifest, self.discover_lanes, self.sync_lanes, self.load_team
            ),
            "nudge": self.cmd_nudge,
            "await": self.cmd_await,
            "tick": self.cmd_tick,
            "patrol": self.cmd_patrol,
            "procreg": self.cmd_procreg,
            "plan-check": lambda t, a: sys.exit(self.plan_check(t, a.wo)),
            "seat-files": lambda t, a: print(
                json.dumps(self.seat_files(t, self.load_team(t), a.seats), indent=2), file=self.ports.stdout()
            ),
        }[a.cmd](t, a)
