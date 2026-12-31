import errno

from dan.landing.absent_parent import AbsentParent
from dan.landing.bad_dependency import BadDependency
from dan.landing.docs_pass.versions import LEVELS
from dan.landing.feature_store_fault import FeatureStoreFault
from dan.landing.land_files import DRAIN_CHECK
from dan.landing.review.findings import FINDING_KINDS
from dan.landing.shared.commands import GATE, die
from dan.model.errors import FileError
from dan.model.jin_index_unavailable import JinIndexUnavailable


def parser():
    import argparse

    ap = argparse.ArgumentParser(prog="codeteam-land")
    ap.add_argument("manifest")
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("wo-cut")
    p.add_argument("zone")
    p.add_argument("wo")
    p.add_argument("--staff-as-orc", action="store_true")
    p.add_argument(
        "--paths",
        action="extend",
        nargs="+",
        help="[land] v55: the request folder's paths; for orc these plus root_files and the conftest.py files above them (none: the whole tree), for any other zone these and the zone's owned test paths (none: the zone's own paths) plus its deps' paths, root_files and the conftest.py files above them",
    )
    p.add_argument("--parent", help="[land] v55: cut the request as a child of this feature")
    p.add_argument(
        "--depends-on",
        dest="depends_on",
        action="extend",
        nargs="+",
        metavar="CHILD",
        help="[land] v55: with --parent, the sibling children whose interface this one consumes; the request is cut "
        "on its zone plus their zones",
    )
    p.add_argument(
        "--goal",
        help="[land] v55: the request's goal, kept as given in its record (required unless "
        "--staff-as-orc or its live record, or with none its retired one, holds both "
        "goal and done)",
    )
    p.add_argument(
        "--done",
        help="[land] v55: how to tell the request is done, kept as given in its record "
        "(required unless --staff-as-orc or its live record, or with none its retired "
        "one, holds both goal and done)",
    )
    p = sp.add_parser("wo-pull")
    p.add_argument("wo")
    p.add_argument("--landing", action="store_true", help="merge the landing branch instead of integration")
    p = sp.add_parser("land")
    p.add_argument("wo")
    p.add_argument("--with", dest="with_", action="extend", nargs="+")
    p.add_argument("--feature")
    p.add_argument(
        "--fixes",
        action="append",
        metavar="ID",
        help="an open finding or slow-tests follow-up the landing closes; repeated, the whole list, "
        "replacing an earlier land's (omitted: the list is kept)",
    )
    p.add_argument(
        "--doc-level", dest="doc_level", choices=LEVELS, help="the version level of the documents it changes"
    )
    p.add_argument("--doc", help="with --doc-level: that document only (a repo path)")
    p.add_argument("--untested", action="store_true")
    p = sp.add_parser("queue")
    p.add_argument("--waiting-on", dest="waiting_on", metavar="NAME")
    p = sp.add_parser("queue-run")
    p.add_argument("--once", action="store_true")
    p = sp.add_parser("recheck-run")
    p.add_argument("--once", action="store_true")
    p = sp.add_parser("validate-run")
    p.add_argument("--once", action="store_true")
    p = sp.add_parser("land-one")
    p.add_argument("wo")
    p = sp.add_parser("land-hold")
    p.add_argument("wo")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--because")
    g.add_argument("--release", action="store_true")
    p = sp.add_parser("land-next")
    p.add_argument("wo")
    p = sp.add_parser("wo-tag")
    p.add_argument("wo")
    p.add_argument("--feature")
    p.add_argument("--fixes", action="append")
    p = sp.add_parser("feature-done")
    p.add_argument("feature")
    p = sp.add_parser("finding")
    p.add_argument("feature", metavar="feature|change")
    p.add_argument("--wo", action="append")
    p.add_argument("--zone")
    p.add_argument("--where")
    p.add_argument("--severity", type=int, choices=(1, 2, 3))
    p.add_argument("--kind", choices=FINDING_KINDS)
    p.add_argument("--what")
    p.add_argument("--belongs", default="")
    p.add_argument("--same-as", dest="same_as")
    p.add_argument("--receipt", help="the id of the receipt that shows the fault, or none (no run shows it)")
    p = sp.add_parser("findings")
    p.add_argument("feature", nargs="?", metavar="feature|change")
    p.add_argument("--open", action="store_true")
    p.add_argument("--zone")
    p.add_argument("--json", action="store_true")
    p = sp.add_parser("findings-count")
    p.add_argument("--zone")
    p.add_argument("--until")
    p.add_argument("--json", action="store_true")
    p = sp.add_parser("backfill-wos")
    p.add_argument("--since", required=True)
    p.add_argument("--dry-run", action="store_true")
    p = sp.add_parser("tool-check")
    p.add_argument("paths", nargs="*")
    p.add_argument("--wo", help="the work order or change the findings are recorded under")
    p = sp.add_parser("g7-check")
    p.add_argument("folders", nargs="+", metavar="ZONE=FOLDER")
    p = sp.add_parser("finding-drop")
    p.add_argument("id")
    p.add_argument("--reason", required=True)
    p = sp.add_parser("finding-rekind")
    p.add_argument("id")
    p.add_argument("--kind", required=True, choices=FINDING_KINDS)
    p.add_argument("--severity", type=int, choices=(1, 2, 3))
    p.add_argument("--zone")
    p = sp.add_parser("reviewed")
    p.add_argument("feature")
    p = sp.add_parser("doc-fix")
    p.add_argument("wo")
    p.add_argument("-m", "--message", required=True)
    p = sp.add_parser("first-time")
    p.add_argument("--days", type=float)
    p.add_argument("--json", action="store_true")
    p.add_argument("--since")
    p = sp.add_parser("layers")
    p.add_argument("--ref")
    p.add_argument("--json", action="store_true")
    p.add_argument("--feature", help="only the violations the feature's latest round introduced")
    p.add_argument("--change", help="[land] v55: only the violations the published change introduced")
    p = sp.add_parser("land-cancel")
    p.add_argument("wo")
    p.add_argument("--reason", default=None)
    p = sp.add_parser("wo-retire")
    p.add_argument("wo")
    p.add_argument("--force", action="store_true")
    p.add_argument("--reason", default=None)
    p = sp.add_parser("folder-remove")
    p.add_argument("wo")
    p.add_argument("--force", action="store_true")
    p.add_argument("--drop", action="store_true")
    p.add_argument("--reason", default=None)
    p = sp.add_parser("folder-widen")
    p.add_argument("wo")
    p.add_argument(
        "--tree", required=True, help="the work order's request folder (its record's tree), not a path to add"
    )
    p.add_argument(
        "--check",
        action="store_true",
        help="list the paths the folder lacks; no write to it or its record; exit 1 if any",
    )
    p.add_argument(
        "paths", nargs="*",
        help="paths to add to the request folder with ccwuji need, relative to the repo; none: the record's target",
    )
    sp.add_parser("zone-moves")
    sp.add_parser(DRAIN_CHECK).add_argument("--json", action="store_true")
    p = sp.add_parser("join")
    p.add_argument("wo")
    p = sp.add_parser("zit")
    p.add_argument("zone")
    p = sp.add_parser("zone-push")
    p.add_argument("zone")
    sp.add_parser("docs-close")
    p = sp.add_parser("squash")
    p.add_argument("zone")
    p.add_argument(
        "--fixes",
        action="append",
        dest="fixes",
        metavar="ID",
        help="an open finding or slow-tests follow-up this squash fixes",
    )
    p.add_argument(
        "-m",
        "--message",
        dest="message",
        default=None,
        help="names the first squash (default: squash zone/<zone>); on a rework, replaces the squash's "
        "description (omitted: kept)",
    )
    p = sp.add_parser("squash-withdraw")
    p.add_argument("zone")
    p.add_argument("--reason", required=True)
    p = sp.add_parser("show")
    p.add_argument("change")
    p.add_argument("--since-approval", action="store_true")
    p = sp.add_parser("fix-folder")
    p.add_argument("change")
    p = sp.add_parser("fold")
    p.add_argument("zone")
    p.add_argument("--fix", required=True, metavar="REQUEST", help="Kong's fix request, folded into the zone's squash")
    p = sp.add_parser("approve")
    p.add_argument("change")
    p.add_argument("commit", nargs="?")
    p.add_argument(
        "--with-fix",
        metavar="REQUEST",
        default=None,
        help="Kong's fix request on top of the reviewed squash, recorded before it is folded",
    )
    p = sp.add_parser("send-back")
    p.add_argument("change")
    p.add_argument("commit")
    p.add_argument(
        "--finding",
        action="append",
        nargs=3,
        required=True,
        metavar=("WHERE", "SEVERITY", "WHAT"),
        help="one finding: WHERE as <path>:<line>[-<line>], SEVERITY 1, 2 or 3, WHAT the problem. Not "
        "for a security finding: under rule 12 it is filed after publish with "
        "`finding <change> --kind security` and holds nothing",
    )
    p = sp.add_parser("sent-back-drop")
    p.add_argument("change")
    p.add_argument(
        "--reason",
        required=True,
        type=lambda s: s if s.strip() else ap.error("argument --reason: a reason is required, not a blank one"),
    )
    p = sp.add_parser("would-merge")
    p.add_argument("change")
    p = sp.add_parser("land-change")
    p.add_argument("change", nargs="?")
    p.add_argument(
        "--all",
        action="store_true",
        help="land every approved squash as one batch, or add them to the landing that waits, before its G7",
    )
    p = sp.add_parser("land-verdict")
    p.add_argument("change", nargs="?")
    p.add_argument("verdict", choices=("pass", "fail"))
    p.add_argument(
        "--failure",
        action="append",
        help="fail: one failure, as <file:line what>, or a text that names no place (filed to orc once)",
    )
    p = sp.add_parser("g7-run")
    run = p.add_mutually_exclusive_group()
    run.add_argument("--step", metavar="STEP", help="rerun only this G7 step on the staged tip")
    run.add_argument("--second", action="store_true", help="run the kits named by reach-answer")
    p = sp.add_parser("reach-answer")
    p.add_argument("batch")
    p.add_argument("kits", metavar="kit", nargs="+")
    p.add_argument("--reason")
    p = sp.add_parser("back-out")
    p.add_argument("--hold", action="append", metavar="CHANGE")
    p.add_argument("--because", action="append", metavar="REASON", help="the reason for the --hold in the same place")
    p = sp.add_parser("wo-hold")
    p.add_argument("wo", nargs="?")
    p.add_argument("--because")
    p.add_argument("--release", action="store_true")
    p = sp.add_parser("revert")
    p.add_argument("wo")
    sp.add_parser("install-hook")
    sp.add_parser("ensure-ccwuji")
    sp.add_parser("accept-positions")
    p = sp.add_parser("file-fix-forwards")
    p.add_argument("changes", nargs="+", metavar="CHANGE")
    p = sp.add_parser("keep-sync")
    p.add_argument("branch")
    sp.add_parser("docs-next")
    sp.add_parser("docs-done").add_argument("id", type=int)
    sp.add_parser("docs-review-count")
    p = sp.add_parser("docs-land")
    p.add_argument("wo")
    p.add_argument("--job", type=int, default=None)
    sp.add_parser("alpha-install")
    p = sp.add_parser("host-reserve")
    p.add_argument("host")
    p.add_argument("minutes", type=float)
    p.add_argument("--reason", required=True)
    p = sp.add_parser("host-release")
    p.add_argument("host")
    p = sp.add_parser("alpha-bisect")
    p.add_argument("hash")
    p = sp.add_parser("promote")
    p.add_argument("hash", nargs="?")
    p = sp.add_parser("service")
    p.add_argument("action", choices=("install", "remove", "status"))
    sp.add_parser("validate-suite").add_argument("--only", action="append", dest="only")
    p = sp.add_parser("migrate")
    p.add_argument("step", choices=("plan", "check", "adopt", "lanes", "requests", "reverts", "retire"))
    p.add_argument("--only", action="extend", nargs="+", choices=("lane", "exchange", "integration", "done"))
    p.add_argument("--force-unchecked", action="store_true")
    p.add_argument(
        "--known-failing",
        action="extend",
        nargs="+",
        help="adopt: zones Bob accepts as red at the move (each gets a work order)",
    )
    p.add_argument("--reason", default=None)
    return ap


def main(open_ports, argv):
    a = parser().parse_args(argv)
    ports = open_ports()
    with ports.manifest_scope(a.manifest):
        make_team, commands = ports.dispatch()
        team = make_team(
            a.manifest,
            create=not (
                (a.cmd == "migrate" and a.step == "plan")
                or a.cmd in ("findings-count", "docs-review-count", "folder-widen", DRAIN_CHECK)
            ),
        )
        try:
            commands[a.cmd](team, a)
        except (AbsentParent, BadDependency, FeatureStoreFault) as error:
            die(ports, f"{a.cmd} refused: {error}", error.exit_code)
        except FileError as error:
            if error.errno != errno.ETIMEDOUT:
                raise
            die(ports, f"{a.cmd} refused: {error.filename}: {error.strerror}; run it again")
        except JinIndexUnavailable as error:
            die(ports, f"{a.cmd} refused: {error}; run it again", GATE)
