from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from dan.paths.program_name import program_name
from dan.runtime.api_resume.backup_sweep import cmd_backup_sweep
from dan.runtime.api_resume.branches import cmd_branch_audit
from dan.runtime.api_resume.builds import sweep_builds_and_units
from dan.runtime.api_resume.resume import cmd_compact_now
from dan.runtime.api_resume.settings import CRON_JOBS
from dan.runtime.api_resume.sweep import cmd_sweep, cmd_sweep_branches
from dan.runtime.api_resume.wake import cmd_wake, run_elsewhere
from dan.runtime.codex_trust_copy_command import codex_trust_copy_command
from dan.runtime.doors.cmd_decide import cmd_decide
from dan.runtime.doors.cmd_install_tool import cmd_install_tool
from dan.runtime.doors.cmd_milestone import cmd_milestone
from dan.runtime.doors.commands_parser import commands_parser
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
from dan.runtime.doors.integration import cmd_discard, cmd_integrate
from dan.runtime.doors.publish import cmd_publish
from dan.runtime.doors.push import cmd_pull_down, cmd_push_up
from dan.runtime.doors.ready import cmd_ready, cmd_register
from dan.runtime.guides import cmd_link_guides
from dan.runtime.init.create import cmd_init
from dan.runtime.manifest_env import manifest_env

from .resources import Resources


class Commands(Resources):
    install_path_default: str | None = None

    @staticmethod
    def parse(usage: str | None, argv: list[str], install_path_default: str | None = None) -> argparse.Namespace:
        return commands_parser(usage, install_path_default).parse_args(argv)

    def main(self, a=None):
        from .lane_sync import sync_lanes_command

        if a is None:
            a = self.parse(self.usage, self.ports.arguments(), self.install_path_default)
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
        if a.cmd == "codex-trust-copy":
            sys.exit(codex_trust_copy_command(self, a))
        t = self.Team(a.manifest)
        if a.cmd in CRON_JOBS:
            self.ports.env.update(manifest_env(t.manifest))
            other = run_elsewhere(self.ports, t)
            if other:
                if a.cmd != "wake":
                    print(
                        f"{t.product} is run from {other} by that checkout's tools: this checkout's {a.cmd} stands "
                        f"aside (D458)",
                        file=self.ports.stdout(),
                    )
                return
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
        if self.ports.files.exists(t.home / "v2" / "up"):
            if a.cmd == "wake":
                if getattr(a, "plan", False):
                    print(
                        f"{t.product} runs on {program_name('codeteam')} v2: v1's wake stands aside (cron runs codeteam2 ensure-loop)",
                        file=self.ports.stdout(),
                    )
                    return
                # cron's minute: keep the team's herdr server and v2 loop running (after a crash or a reboot).
                self.ports.run(
                    [self.ports.python, str(self.TOOL_DIR / "v2" / "bin" / "codeteam2"), "ensure-loop", t.manifest]
                )
                return
            if a.cmd == "patrol":
                return
            if a.cmd in ("launch", "sleep"):
                sys.exit(
                    f"{t.product} runs on {program_name('codeteam')} v2 (herdr): use {self.TOOL_DIR / 'v2' / 'bin' / 'codeteam2'} "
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
            "publish": cmd_publish,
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
            "patrol": self.cmd_patrol,
            "procreg": self.cmd_procreg,
            "plan-check": lambda t, a: sys.exit(self.plan_check(t, a.wo)),
            "seat-files": lambda t, a: print(
                json.dumps(self.seat_files(t, self.load_team(t), a.seats), indent=2), file=self.ports.stdout()
            ),
        }[a.cmd](t, a)
