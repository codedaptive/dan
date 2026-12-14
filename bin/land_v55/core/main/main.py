# main: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

# ---------------------------------------------------------------- main

def main(argv):
    import argparse
    ap = argparse.ArgumentParser(prog="codeteam-land")
    ap.add_argument("manifest")
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("wo-cut"); p.add_argument("zone"); p.add_argument("wo")
    p.add_argument("--staff-as-orc", action="store_true")
    p.add_argument("--paths", action="extend", nargs="+", help="[land] v55: the request folder's paths; for orc these plus root_files and the conftest.py files above them (none: the whole tree), for any other zone these and the zone's owned test paths (none: the zone's own paths) plus its deps' paths, root_files and the conftest.py files above them")
    p.add_argument("--with", dest="with_", action="extend", nargs="+", metavar="ZONE|ZONE/REQUEST",
                   help="[land] v55: cut the request on a merge of its zone's tip with each partner's side "
                        "(ccwuji folder request --with)")
    p.add_argument("--goal", help="[land] v55: the request's goal, kept as given in its record (required unless "
                                  "--staff-as-orc or its live record, or with none its retired one, holds both "
                                  "goal and done)")
    p.add_argument("--done", help="[land] v55: how to tell the request is done, kept as given in its record "
                                  "(required unless --staff-as-orc or its live record, or with none its retired "
                                  "one, holds both goal and done)")
    p = sp.add_parser("wo-pull"); p.add_argument("wo")
    p.add_argument("--landing", action="store_true", help="merge the landing branch instead of integration")
    p = sp.add_parser("land"); p.add_argument("wo"); p.add_argument("--with", dest="with_", action="extend", nargs="+")
    p.add_argument("--feature")
    p.add_argument("--fixes", action="append", metavar="ID",
                   help="an open finding or slow-tests follow-up the landing closes; repeated, the whole list, "
                        "replacing an earlier land's (omitted: the list is kept)")
    p.add_argument("--doc-level", dest="doc_level", choices=LEVELS, help="the version level of the documents it changes")
    p.add_argument("--doc", help="with --doc-level: that document only (a repo path)")
    p.add_argument("--untested", action="store_true")
    p = sp.add_parser("queue"); p.add_argument("--waiting-on", dest="waiting_on", metavar="NAME")
    p = sp.add_parser("queue-run"); p.add_argument("--once", action="store_true")
    p = sp.add_parser("recheck-run"); p.add_argument("--once", action="store_true")
    p = sp.add_parser("validate-run"); p.add_argument("--once", action="store_true")
    p = sp.add_parser("land-one"); p.add_argument("wo")
    p = sp.add_parser("land-hold"); p.add_argument("wo")
    g = p.add_mutually_exclusive_group(); g.add_argument("--because"); g.add_argument("--release", action="store_true")
    p = sp.add_parser("land-next"); p.add_argument("wo")
    p = sp.add_parser("wo-tag"); p.add_argument("wo"); p.add_argument("--feature"); p.add_argument("--fixes", action="append")
    p = sp.add_parser("feature-done"); p.add_argument("feature")
    p = sp.add_parser("finding"); p.add_argument("feature", metavar="feature|change")
    p.add_argument("--wo", action="append")
    p.add_argument("--zone"); p.add_argument("--where"); p.add_argument("--severity", type=int, choices=(1, 2, 3))
    p.add_argument("--kind", choices=FINDING_KINDS); p.add_argument("--what"); p.add_argument("--belongs", default="")
    p.add_argument("--same-as", dest="same_as")
    p.add_argument("--receipt", help="the id of the receipt that shows the fault, or none (no run shows it)")
    p = sp.add_parser("findings"); p.add_argument("feature", nargs="?", metavar="feature|change")
    p.add_argument("--open", action="store_true")
    p.add_argument("--zone")
    p.add_argument("--json", action="store_true")
    p = sp.add_parser("findings-count"); p.add_argument("--zone"); p.add_argument("--until")
    p.add_argument("--json", action="store_true")
    p = sp.add_parser("backfill-wos"); p.add_argument("--since", required=True)
    p.add_argument("--dry-run", action="store_true")
    p = sp.add_parser("tool-check"); p.add_argument("paths", nargs="*")
    p.add_argument("--wo", help="the work order or change the findings are recorded under")
    p = sp.add_parser("g7-check"); p.add_argument("folders", nargs="+", metavar="ZONE=FOLDER")
    p = sp.add_parser("finding-drop"); p.add_argument("id"); p.add_argument("--reason", required=True)
    p = sp.add_parser("finding-rekind"); p.add_argument("id")
    p.add_argument("--kind", required=True, choices=FINDING_KINDS)
    p.add_argument("--severity", type=int, choices=(1, 2, 3)); p.add_argument("--zone")
    p = sp.add_parser("reviewed"); p.add_argument("feature")
    p = sp.add_parser("doc-fix"); p.add_argument("wo"); p.add_argument("-m", "--message", required=True)
    p = sp.add_parser("first-time"); p.add_argument("--days", type=float); p.add_argument("--json", action="store_true")
    p.add_argument("--since")
    p = sp.add_parser("layers"); p.add_argument("--ref"); p.add_argument("--json", action="store_true")
    p.add_argument("--feature", help="only the violations the feature's latest round introduced")
    p.add_argument("--change", help="[land] v55: only the violations the published change introduced")
    p = sp.add_parser("land-cancel"); p.add_argument("wo"); p.add_argument("--reason", default=None)
    p = sp.add_parser("wo-retire"); p.add_argument("wo"); p.add_argument("--force", action="store_true")
    p.add_argument("--reason", default=None)
    p = sp.add_parser("folder-remove"); p.add_argument("wo"); p.add_argument("--force", action="store_true")
    p.add_argument("--drop", action="store_true"); p.add_argument("--reason", default=None)
    p = sp.add_parser("folder-widen"); p.add_argument("wo")
    p.add_argument("--tree", required=True, help="the work order's request folder (its record's tree), not a path to add")
    p.add_argument("--check", action="store_true", help="list the paths the folder lacks; no write to it or its record; exit 1 if any")
    sp.add_parser(DRAIN_CHECK).add_argument("--json", action="store_true")
    p = sp.add_parser("set"); p.add_argument("name")
    p.add_argument("members", nargs="*", metavar="ZONE:WO", help="the set's members, in the order they land")
    p.add_argument("--end", action="store_true", help="end the set")
    p = sp.add_parser("join"); p.add_argument("wo")
    p = sp.add_parser("zit"); p.add_argument("zone")
    p.add_argument("--fresh", action="store_true",
                   help="every check whose last receipt is not proven runs fresh (`ccjin run --fresh`); "
                        "a proven receipt answers")
    p = sp.add_parser("squash"); p.add_argument("zone")
    p.add_argument("--fixes", action="append", dest="fixes", metavar="ID", help="an open finding or slow-tests follow-up this squash fixes")
    p.add_argument("-m", "--message", dest="message", default=None,
                   help="names the first squash (default: squash zone/<zone>); on a rework, replaces the squash's "
                        "description (omitted: kept)")
    p = sp.add_parser("squash-withdraw"); p.add_argument("zone"); p.add_argument("--reason", required=True)
    p = sp.add_parser("show"); p.add_argument("change"); p.add_argument("--since-approval", action="store_true")
    p = sp.add_parser("fix-folder"); p.add_argument("change")
    p = sp.add_parser("fold"); p.add_argument("zone")
    p.add_argument("--fix", required=True, metavar="REQUEST", help="Kong's fix request, folded into the zone's squash")
    p = sp.add_parser("approve"); p.add_argument("change"); p.add_argument("commit", nargs="?")
    p.add_argument("--with-fix", metavar="REQUEST", default=None,
                   help="Kong's fix request on top of the reviewed squash, recorded before it is folded")
    p = sp.add_parser("send-back"); p.add_argument("change"); p.add_argument("commit")
    p.add_argument("--finding", action="append", nargs=3, required=True, metavar=("WHERE", "SEVERITY", "WHAT"),
                   help="one finding: WHERE as <path>:<line>[-<line>], SEVERITY 1, 2 or 3, WHAT the problem. Not "
                        "for a security finding: under rule 12 it is filed after publish with "
                        "`finding <change> --kind security` and holds nothing")
    p = sp.add_parser("sent-back-drop"); p.add_argument("change"); p.add_argument("--reason", required=True, type=lambda s: s if s.strip() else ap.error("argument --reason: a reason is required, not a blank one"))
    p = sp.add_parser("would-merge"); p.add_argument("change")
    p = sp.add_parser("land-change"); p.add_argument("change", nargs="?")
    p.add_argument("--all", action="store_true", help="land every approved squash as one batch, or add them to "
                   "the landing that waits, before its G7")
    p = sp.add_parser("land-verdict"); p.add_argument("change", nargs="?")
    p.add_argument("verdict", choices=("pass", "fail"))
    p.add_argument("--failure", action="append", help="fail: one failure, as <file:line what>, or a "
                   "text that names no place (filed to orc once)")
    sp.add_parser("g7-run")
    p = sp.add_parser("back-out"); p.add_argument("--hold", action="append", metavar="CHANGE")
    p.add_argument("--because", action="append", metavar="REASON", help="the reason for the --hold in the same place")
    p = sp.add_parser("wo-hold"); p.add_argument("wo", nargs="?"); p.add_argument("--because")
    p.add_argument("--release", action="store_true")
    p = sp.add_parser("revert"); p.add_argument("wo")
    sp.add_parser("install-hook")
    sp.add_parser("ensure-ccwuji")
    sp.add_parser("accept-positions")
    p = sp.add_parser("keep-sync"); p.add_argument("branch")
    sp.add_parser("docs-next")
    sp.add_parser("docs-done").add_argument("id", type=int)
    sp.add_parser("docs-review-count")
    sp.add_parser("docs-land").add_argument("wo")
    sp.add_parser("alpha-install")
    p = sp.add_parser("host-reserve"); p.add_argument("host"); p.add_argument("minutes", type=float)
    p.add_argument("--reason", required=True)
    p = sp.add_parser("host-release"); p.add_argument("host")
    p = sp.add_parser("alpha-bisect"); p.add_argument("hash")
    p = sp.add_parser("promote"); p.add_argument("hash", nargs="?")
    p = sp.add_parser("service"); p.add_argument("action", choices=("install", "remove", "status"))
    sp.add_parser("validate-suite").add_argument("--only", action="append", dest="only")
    sp.add_parser("migrate-v54")
    p = sp.add_parser("migrate"); p.add_argument("step", choices=("plan", "check", "adopt", "lanes", "requests", "reverts",
                                                                   "retire"))
    p.add_argument("--only", action="extend", nargs="+", choices=("lane", "exchange", "integration", "done"))
    p.add_argument("--force-unchecked", action="store_true")
    p.add_argument("--known-failing", action="extend", nargs="+", help="adopt: zones Bob accepts as red at the move (each gets a work order)")
    p.add_argument("--reason", default=None)
    a = ap.parse_args(argv)
    previous = os.environ.get("CODETEAM_MANIFEST")
    os.environ["CODETEAM_MANIFEST"] = os.path.abspath(os.path.expanduser(a.manifest))
    try:
        team = Team(a.manifest, create=not ((a.cmd == "migrate" and a.step == "plan")
                                            or a.cmd in ("findings-count", "docs-review-count", "folder-widen", DRAIN_CHECK)))
        {"wo-cut": cmd_wo_cut, "wo-pull": cmd_wo_pull, "land": cmd_land, "queue": cmd_queue,
         "queue-run": cmd_queue_run, "recheck-run": cmd_recheck_run, "land-one": cmd_land_one, "land-hold": cmd_land_hold, "land-next": cmd_land_next, "wo-tag": cmd_wo_tag, "feature-done": cmd_feature_done,
         "finding": cmd_finding, "findings": cmd_findings, "findings-count": cmd_findings_count,
         "backfill-wos": cmd_backfill_wos,
         "tool-check": cmd_tool_check, "g7-check": cmd_g7_check,
         "finding-drop": cmd_finding_drop, "finding-rekind": rekind_finding, "reviewed": cmd_reviewed,
         "doc-fix": cmd_doc_fix,
         "first-time": cmd_first_time, "layers": cmd_layers,
         "land-cancel": cmd_land_cancel, "wo-retire": cmd_wo_retire, "wo-hold": cmd_wo_hold, "folder-remove": cmd_folder_remove,
         "folder-widen": cmd_folder_widen, DRAIN_CHECK: cmd_drain_check,
         "set": cmd_set, "join": cmd_join, "zit": cmd_zit, "squash": cmd_squash, "squash-withdraw": cmd_squash_withdraw, "show": cmd_show, "approve": cmd_approve,
         "fix-folder": cmd_fix_folder, "fold": cmd_fold,
         "send-back": cmd_send_back,
         "sent-back-drop": cmd_sent_back_drop,
         "would-merge": cmd_would_merge, "land-change": cmd_land_change, "land-verdict": cmd_land_verdict,
         "g7-run": cmd_g7_run, "back-out": cmd_back_out,
         "revert": cmd_revert, "install-hook": cmd_install_hook, "ensure-ccwuji": cmd_ensure_ccwuji,
         "accept-positions": cmd_accept_positions,
         "keep-sync": cmd_keep_sync,
         "docs-next": cmd_docs_next, "docs-done": cmd_docs_done, "docs-review-count": cmd_docs_review_count,
         "docs-land": cmd_docs_land,
         "alpha-install": cmd_alpha_install,
         "alpha-bisect": cmd_alpha_bisect, "host-reserve": cmd_host_reserve, "host-release": cmd_host_release,
         "validate-run": cmd_validate_run, "promote": cmd_promote, "migrate": cmd_migrate, "service": cmd_service,
         "validate-suite": cmd_validate_suite, "migrate-v54": cmd_migrate_v54}[a.cmd](team, a)
    finally:
        if previous is None:
            os.environ.pop("CODETEAM_MANIFEST", None)
        else:
            os.environ["CODETEAM_MANIFEST"] = previous
