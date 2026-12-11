from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs
# Over 150 lines: main builds codeteam's whole argparse parser in one function, as
# scripts/interface/command_items.py reads a parser statement by statement within one file.


def main():
    ap = host.argparse.ArgumentParser(prog="codeteam", description=host.__doc__,
                                 formatter_class=host.argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def p(name, *extra, manifest_help=None, **kw):
        sp = sub.add_parser(name, **kw)
        sp.add_argument("manifest", help=manifest_help)
        return sp

    sp = p("init", manifest_help="the team's manifest file", description=(
        "Set a team up from its manifest: the chosen lanes' worktrees, the branch line, session folders, "
        "roles and trusted launch folders. Choose the lanes with --lanes A,B or --all-lanes."))
    sp.add_argument("--lanes", default="", help="lanes to set up, as A,B, instead of --all-lanes; with neither, "
                    "the manifest's pilot list (init exits asking for lanes if it has none and the repo has some)")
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
    sp.add_argument("--also", action="append", default=[],
                    help="also wake on General lines containing this text (repeatable)")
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
    sp.add_argument("--untested", default="", help="push without a test record; the reason goes in the commit as Untested:. It does not skip the walls check")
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
    sp.add_argument("--picks", default="", help="file of exchange commits to take, one per line; "
                    "a named feature with commits left over stays on exchange for a later set (R-291)")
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
    sp.add_argument("--superseded-by", default="", help="a commit on the lane that carries this lead's work in a later "
                    "lead's squash (WB1): the branch goes, here and on GitHub")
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
    # No manifest: it reads one worktree's codegraph index, whatever team the tree belongs to.
    sp = sub.add_parser("preflight-lookup")
    sp.add_argument("files", nargs="*")
    sp.add_argument("-p", "--worktree", default=".")

    a = ap.parse_args()
    if a.cmd == "preflight-lookup":
        host.sys.exit(host.preflight_lookup_cli(a.worktree, a.files))
    t = host.Team(a.manifest)
    # A team another checkout's tools run, seen through a copy of its manifest here: no cron job of this checkout acts
    # on it, not even a dry run, which would answer by this checkout's rules. Wake runs every minute: silent.
    if a.cmd in host.CRON_JOBS:
        other = host.run_elsewhere(t)
        if other:
            if a.cmd != "wake":
                print(f"{t.product} is run from {other} by that checkout's tools: this checkout's {a.cmd} stands "
                      f"aside (D458)")
            return
    # A HALTED file beside the registry stops every cron job for the team, not only wake
    # (2026-10-23): sweep removes worktrees and branches, patrol and tick post and type.
    if a.cmd in host.CRON_JOBS and \
            not getattr(a, "dry_run", False) and (host.registry_file(t).parent / "HALTED").exists():
        if a.cmd == "sweep":
            # A halted team's idle build output still goes (2026-11-05: halting tessera would have kept 220 GB);
            # nothing else of the sweep runs: no worktree or branch is removed while it is halted.
            host.sweep_builds_and_units(t, host.load_team(t), False, builds_only=True)
        return         # a halted team: no cron job acts (a --dry-run only reads, so it still runs)
    # A team running on codeteam v2 has its runtime in herdr: `codeteam2 up` writes team/v2/up and
    # `codeteam2 down` removes it. v1's runtime jobs leave that team alone; its process jobs (sweep,
    # rotate) still run (2026-10-25, team-forge moving to v2).
    if (t.home / "v2" / "up").exists():
        if a.cmd == "wake":
            if getattr(a, "plan", False):
                print(f"{t.product} runs on codeteam v2: v1's wake stands aside (cron runs codeteam2 ensure-loop)")
                return
            # cron's minute: keep the team's herdr server and v2 loop running (after a crash or a reboot).
            host.subprocess.run([host.sys.executable, str(host.TOOL_DIR / "v2" / "bin" / "codeteam2"), "ensure-loop", t.manifest])
            return
        if a.cmd in ("tick", "patrol"):
            return
        if a.cmd in ("launch", "sleep"):
            host.sys.exit(f"{t.product} runs on codeteam v2 (herdr): use {host.TOOL_DIR / 'v2' / 'bin' / 'codeteam2'} "
                     f"{a.cmd} {t.manifest}")
    rc = {"init": host.cmd_init, "launch": host.cmd_launch, "status": host.cmd_status, "say": host.cmd_say,
     "teardown": host.cmd_teardown, "push-up": host.cmd_push_up, "pull-down": host.cmd_pull_down,
     "integrate": host.cmd_integrate, "promote": host.cmd_promote, "discard": host.cmd_discard,
     "snapshot": host.cmd_snapshot, "drop": host.cmd_drop, "sleep": host.cmd_sleep,
     "repin": host.cmd_repin, "trust": host.cmd_trust, "watch": host.cmd_watch,
     "link-guides": host.cmd_link_guides, "roles": host.cmd_roles, "rotate": host.cmd_rotate, "unit": host.cmd_unit,
     # share/codeteam_sync_lanes.py, imported only when this command runs (as tm_exclude_team imports codeteam_tm).
     "sync-lanes": lambda t, a: host.sys.path.insert(0, str(host.TOOL_DIR / "share")) or __import__("codeteam_sync_lanes")
         .sync_lanes_command(t, a.manifest, host.discover_lanes, host.sync_lanes, host.load_team),
     "squash": host.cmd_squash, "backup": host.cmd_backup, "ready": host.cmd_ready, "register": host.cmd_register, "nudge": host.cmd_nudge, "await": host.cmd_await,
     "tick": host.cmd_tick, "wake": host.cmd_wake, "sweep": host.cmd_sweep, "sweep-accepted": host.cmd_sweep_accepted, "patrol": host.cmd_patrol, "compact-now": host.cmd_compact_now, "branch-audit": host.cmd_branch_audit, "sweep-branches": host.cmd_sweep_branches, "procreg": host.cmd_procreg,
     "approve": host.cmd_approve, "retire": host.cmd_retire, "accept": host.cmd_accept,
     "remove-worktree": host.cmd_remove_worktree, "plan-check": lambda t, a: host.sys.exit(host.plan_check(t, a.wo)),
     "seat-files": lambda t, a: print(host.json.dumps(host.seat_files(t, host.load_team(t), a.seats), indent=2))}[a.cmd](t, a)
    if a.cmd == "branch-audit":
        host.sys.exit(rc)    # 1 when there is anything to clean up (its docstring); other commands exit 0 here
