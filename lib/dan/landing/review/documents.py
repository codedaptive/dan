"""Documents for landing reviews."""
import copy
import json
from pathlib import Path

from dan.landing.comment_only.changes import diff_code_files, diff_test_moves
from dan.landing.comment_only.labels import moves_label
from dan.landing.landing.workspace import Lock
from dan.landing.queue.entries import entry_path
from dan.landing.queue.members import owe_member_moves
from dan.landing.queue.walls import outside_walls
from dan.landing.shared.commands import die, git, out
from dan.landing.shared.records import save_record
from dan.ports.landing import LandingPorts
from dan.review.documents import (
    doc_fix_message,
    doc_fix_refusal,
    doc_fix_reviewer,
    move_doc_fix_tip,
)

from .records import review_path


def doc_fix_records(team, rec: dict, row_path: Path, row: dict, *, ports: LandingPorts) -> list[tuple[Path, dict]]:
    """The records besides the work order's own that hold its tip, as (path, record): its queue entry first, its
    review row second, then its set partners' review rows (a missing partner row is skipped). Read before the commit,
    so a missing queue entry stops doc-fix with nothing changed."""
    entry_file = entry_path(team, rec["wo"], ports=ports) or die(ports, f"{rec['wo']}: no queue entry holds it; run land again")
    partners = [review_path(team, o['wo']) for o in row.get("with", [])]
    return [(entry_file, json.loads(ports.files.read_text(entry_file))), (row_path, row),
            *((p, json.loads(ports.files.read_text(p))) for p in partners if ports.files.exists(p))]


def doc_fix_move_tip(rec: dict, records: list[tuple[Path, dict]], old: str, new: str, changed: list[str]) -> None:
    """move_doc_fix_tip over rec and doc_fix_records' records: the entry, the review row, the partners' rows."""
    move_doc_fix_tip(rec, records[0][1], records[1][1], [r for _, r in records[2:]], old, new, changed)


def doc_fix_owe_moves(team, rec: dict, entry: dict, moves: list[dict], *, ports: LandingPorts) -> None:
    """doc-fix's test moves on its queue entry (owe_member_moves) and on rec["moved_tests"] (D576). A record that
    skipped its build carries the test-move label instead of its docs-only or comment-only one, so its landing still
    counts as a building landing for rechecks (intervening_landings); a building record gets no label."""
    if moves:
        owe_member_moves(team, entry, rec, moves, ports=ports)
        rec["moved_tests"] = rec.get("moved_tests", []) + moves
        if rec.get("no_build"):
            rec["no_build"] = moves_label(rec["moved_tests"])


def doc_fix_facts(team, rec: dict, env: dict, *, ports: LandingPorts) -> tuple[str, dict]:
    """The tree object the tree's files would commit as, staged with `add -A` in the index file env names, and
    doc_fix_refusal's facts about its delta from HEAD: D412's detector (diff_code_files) less the test moves into
    integration or validation (diff_test_moves), then the code-read documents (code_read_docs), as "code"; the
    documents that take the request crew (doc_fix_crew_docs) as "crew"; every test move as "moves", the paths of the
    moves into unit as "unit_moves" (D576), the zone's walls, and whether the team runs branch flow v5.5 as "v55"
    (a stand-in team without the attribute is v5.5, the default for a landing team)."""
    tree, branch = rec["tree"], rec["branch"]
    git(ports, tree, "add", "-A", env=env)
    written = git(ports, tree, "write-tree", env=env).stdout.strip()
    delta = diff_code_files(ports, tree, "HEAD", written, team.c("docs_only_suffixes", [".md"]))
    found = delta and diff_test_moves(ports, tree, "HEAD", written, delta[1], team.c("test_globs", []))
    if found is None:
        die(ports, f"{rec['wo']}: git diff HEAD {written} failed in {tree}", 1)
    merging = git(ports, tree, "rev-parse", "-q", "--verify", "MERGE_HEAD", check=False).returncode == 0
    head_ref = git(ports, tree, "symbolic-ref", "-q", "HEAD", check=False).stdout.strip()
    return written, {"wo": rec["wo"], "branch": branch, "on_branch": head_ref == f"refs/heads/{branch}" and not merging,
                     "head": out(ports, tree, "rev-parse", "HEAD"), "tip": rec["tip"], "changed": delta[0],
                     "outside": outside_walls(team, rec, delta[0], ports=ports),
                     "code": found[1] + ports.code_read_docs(team, delta[0]), "crew": ports.doc_fix_crew_docs(team, delta[0]),
                     "moves": found[0],
                     "unit_moves": [move["path"] for move in found[0] if move["group"] == "unit"],
                     "v55": getattr(team, "v55", True) is True}


def doc_fix_commit(team, rec: dict, message: str, *, ports: LandingPorts) -> tuple[str, list[str], list[dict]]:
    """Commit the tree's uncommitted changes, new files included, onto its reviewed tip: the new commit, the files
    it changed and its test moves (doc_fix_facts). The delta is staged in a copy of the tree's index in a temporary
    folder, so a refusal leaves the tree's files, index and HEAD as they were. The refusal keeps doc_fix_refusal's
    reason first and adds doc_fix_crew_refusal's whenever crew documents are in the tree, which names every file left
    uncommitted. The branch moves by compare-and-swap from the tip; the caller saves the records, then reads the real
    index from the new commit, whose files are the tree's files."""
    tree = rec["tree"]
    scratch = ports.files.temporary_folder(prefix="doc-fix-")
    try:
        index = Path(scratch) / "index"
        real = Path(tree) / out(ports, tree, "rev-parse", "--git-path", "index")
        if ports.files.exists(real):
            # copy2 keeps the index's mtime: git treats an entry whose file mtime is not older than the index's own
            # as racily clean and rereads it, so a same-size edit in the index's second is still seen as changed.
            ports.files.copy_metadata_and_bytes(real, index)
        written, facts = doc_fix_facts(team, rec, ports.child_env(GIT_INDEX_FILE=str(index)), ports=ports)
        reason = "\n".join(r for r in (doc_fix_refusal(facts), ports.doc_fix_crew_refusal(facts)) if r is not None)
        if reason:
            die(ports, reason)
        ports.files.write_text(Path(scratch) / "message", message)
        new = out(ports, tree, "commit-tree", written, "-p", rec["tip"], "-F", str(Path(scratch) / "message"))
    finally:
        ports.files.discard_folder(scratch)
    git(ports, tree, "update-ref", "-m", "codeteam-land doc-fix", f"refs/heads/{rec['branch']}", new, rec["tip"])
    return new, facts["changed"], facts["moves"]


def cmd_doc_fix(team, a, *, ports: LandingPorts) -> None:
    """A pending Stage 3 reviewer commits its comment and doc fixes, and its test moves into integration or validation,
    in the work order's tree onto the reviewed tip, which moves in every record under one Lock: Stage 2 stands,
    nothing rebuilds or tests, the review stays pending (D574; Bob via creator #4750: "Only changes to code go back
    through the entire process."). Under the same Lock the queue entry owes the integration step for the tests moved
    into integration and the record keeps the moves (D576)."""
    me = ports.session
    row_path = review_path(team, a.wo)
    with Lock(ports, team):
        row = json.loads(ports.files.read_text(row_path)) if ports.files.exists(row_path) else None
        reason = doc_fix_reviewer(row, me)
        if reason:
            die(ports, reason)
        try:
            message = doc_fix_message(a.message, me)
        except ValueError as e:
            die(ports, f"{a.wo}: {e}")
        rec = team.wo(a.wo)
        records = doc_fix_records(team, rec, row_path, row, ports=ports)
        old = rec["tip"]
        try:
            doc_fix_move_tip(copy.deepcopy(rec), copy.deepcopy(records), old, "0" * 40, [])
        except ValueError as e:
            die(ports, f"{a.wo}: its records do not hold {old[:10]} as its tip ({e}); run land again")
        new, changed, moves = doc_fix_commit(team, rec, message, ports=ports)
        doc_fix_move_tip(rec, records, old, new, changed)
        doc_fix_owe_moves(team, rec, records[0][1], moves, ports=ports)
        team.save_wo(rec)
        for path, record in records:
            save_record(ports, path, record)
        git(ports, rec["tree"], "read-tree", new)
        git(ports, rec["tree"], "update-index", "-q", "--refresh")
    print(f"{a.wo}: doc-fix {new[:10]} committed; the tip moved, Stage 2 stands, the review stays pending.\n"
          f"  read it: git -C {rec['tree']} show {new}\n  then: codeteam-land {team.manifest} reviewed {a.wo}")
