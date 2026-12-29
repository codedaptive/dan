from __future__ import annotations

import argparse


def commands_parser(usage: str | None, install_path_default: str | None = None) -> argparse.ArgumentParser:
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
    sp = p(
        "codex-trust-copy",
        manifest_help="the team's manifest file",
        description=(
            "After the one hook approval, copy this team's Codex hook trust and [tui] from the approval profile "
            "into $CODEX_HOME/config.toml, and record the installed hooks file's hash."
        ),
    )
    sp.add_argument("approval_profile", help="the Codex profile file that holds the approval")
    sp.add_argument(
        "--install-path",
        help="install record that takes the hash"
        + (f" (default: {install_path_default})" if install_path_default else ""),
    )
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
    p("publish")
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
    sp = p("milestone")
    sp.add_argument("--read", action="store_true", help="read the team's milestone status")
    sp.add_argument("text", nargs="*")
    sp = sub.add_parser("preflight-lookup")
    sp.add_argument("files", nargs="*")
    sp.add_argument("-p", "--worktree", default=".")
    sp = sub.add_parser("install-tool")
    sp.add_argument("tool", choices=["ccting", "cctao", "ccwuji", "ccjin"])
    sp.add_argument("build")

    return ap
