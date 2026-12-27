# codechi:test zit
import json
from contextlib import nullcontext
from functools import partial
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.approval.accept import cmd_approve
from dan.landing.approval.storage import approved_commit, save_approval
from dan.landing.approval.verify import standing_approval
from dan.landing.documents.squash import cmd_docs_land
from dan.landing.folders.setup import ensure_ccwuji_repo
from dan.landing.land_files import LANDING_FILE
from dan.landing.landing import documentation, membership
from dan.landing.landing.change import cmd_land_change
from dan.landing.landing.integration import zone_squash_commit
from dan.landing.positions import guard
from dan.landing.review.publications import published_change, published_rows
from dan.model.process import Result
from tests.unit.landing_cases import landing_case  # noqa: F401
from test_landing_backout_record import _batch, _git

KEY = "docs:docs-follow-107"
SQUASH = ["squash", "orc", "--only", "rwt-docs-follow-107", "--message=docs: land docs-follow-107"]
WITHDRAW = ["withdraw", "orc", "--only", "rwt-docs-follow-107"]


@pytest.mark.parametrize(
    "ref_commit, prior, comment_only, expected_exit, approved, refusal, expected_calls",
    [
        pytest.param("commit-2", None, True, 5, None, f"{KEY}'s squash moved from commit-1 to commit-2",
                     [SQUASH], id="moved"),
        pytest.param("commit-1", None, True, None, "commit-1", None, [SQUASH], id="current"),
        pytest.param("commit-1", "commit-0", False, 5, None, None,
                     [SQUASH, ["withdraw", "orc", "--only", "rwt-docs-follow-107"]], id="refused-drops-approval"),
        pytest.param("commit-1", None, False, 5, None, None,
                     [SQUASH, ["withdraw", "orc", "--only", "rwt-docs-follow-107"]], id="refused-no-approval"),
    ],
)
def test_docs_land_approves_only_the_current_squash(
    landing_case, monkeypatch, capsys, ref_commit, prior, comment_only, expected_exit, approved, refusal, expected_calls
):
    ports, team = landing_case
    ports.proc.programs["git"] = lambda call: (0, Result({"merge-base": 1, "update-ref": 0}[call.argv[1]]))
    team.save_wo({"wo": "docs-follow-107", "zone": "orc", "workspace": "rwt-docs-follow-107", "zone_boundary": "base"})
    if prior:
        save_approval(ports, team, KEY, prior, "docs-seat", None)
    assert approved_commit(ports, team, KEY) == prior
    calls = []

    def wuji(args, repo):
        calls.append(args)
        return {"change_id": "change-1", "commit": "commit-1"}

    def git(args, repo):
        if args[0] == "for-each-ref":
            return SimpleNamespace(stdout=f"refs/wuji/request-squash/orc/rwt-docs-follow-107 {ref_commit}\n")
        if args[:2] == ["log", "-1"]:
            return SimpleNamespace(stdout="change-1\n")
        if args[0] == "rev-list":
            return SimpleNamespace(stdout="")
        return SimpleNamespace(stdout="docs: follow squash x\n")

    ports.workflow = SimpleNamespace(codeteam_ccwuji=wuji, zit_lock=lambda *args: nullcontext())
    ports.commit_header = Mock(return_value=(["parent"], ["Wuji-Squash-Of: source"]))
    ports.history_git = git
    monkeypatch.setattr(ports.git_history, "merge_bases", lambda *a, **k: ["base"], raising=False)
    ports.history.would_merge = Mock(return_value=SimpleNamespace(clean=True))
    monkeypatch.setattr(documentation, "comment_only_squash", lambda *a: comment_only)
    ports.docs_seat_squash = partial(membership.docs_seat_squash, ports)
    ports.output = Mock()
    queue = SimpleNamespace(note_docs_land=Mock())
    ports.docs_queue = lambda: queue
    ports.error = Mock()
    exit_code = None
    try:
        cmd_docs_land(ports, team, SimpleNamespace(wo="docs-follow-107"))
    except SystemExit as exc:
        exit_code = exc.code

    assert exit_code == expected_exit
    assert calls == expected_calls
    queue.note_docs_land.assert_called_once_with(team.root, "change-1", None)
    ports.error.assert_not_called()
    assert approved_commit(ports, team, KEY) == approved
    landable = standing_approval(ports, team, KEY, zone_squash_commit(ports, team, KEY))
    assert (landable or {}).get("commit_id") == approved
    if refusal:
        assert refusal in capsys.readouterr().err
    if not comment_only:
        record = json.loads(ports.files.read_text(team.dir / "withdrawn" / "change-1.json"))
        assert (record["zone"], record["commit_id"]) == (KEY, "commit-1")


@pytest.mark.parametrize(
    "shape, own, comment_only, expected_exit, expected_calls",
    [
        pytest.param("moved", "docs: follow squash y", True, None, [SQUASH], id="moved-onto-newer-develop"),
        pytest.param("moved", "zone fix y", True, 5, [SQUASH, WITHDRAW], id="moved-own-ineligible-commit"),
        pytest.param("moved", "docs: follow squash y", False, 5, [SQUASH, WITHDRAW], id="moved-not-comment-only"),
        pytest.param("diverged", "docs: follow squash y", True, None, [SQUASH], id="diverged-boundary-joins"),
        pytest.param("ahead", "docs: follow squash y", True, None, [SQUASH], id="ahead-boundary"),
        pytest.param("orphan", "docs: follow squash y", True, 5, [SQUASH, WITHDRAW], id="no-common-history"),
    ],
)
def test_docs_land_counts_subjects_from_the_moved_base(
    tmp_path, monkeypatch, capsys, shape, own, comment_only, expected_exit, expected_calls
):
    ports, team, repo, _, _, _ = _batch(tmp_path, monkeypatch, 0)
    base = _git(repo, "rev-parse", "HEAD")
    for subject in ("develop x", "docs: land docs-315"):
        _git(repo, "commit", "--allow-empty", "-m", subject)
    develop = _git(repo, "rev-parse", "HEAD")
    tree = _git(repo, "rev-parse", "HEAD^{tree}")
    boundary = base
    if shape == "diverged":
        boundary = _git(repo, "commit-tree", tree, "-p", base, "-m", "side z")
    elif shape == "ahead":
        boundary = _git(repo, "commit-tree", tree, "-p", develop, "-m", "zone w")
    elif shape == "orphan":
        boundary = _git(repo, "commit-tree", tree, "-m", "orphan z")
    source = _git(repo, "commit-tree", tree, "-p", boundary if shape == "ahead" else develop,
                  "-m", own)
    squash = _git(repo, "commit-tree", tree, "-p", develop, "-p", source, "-m", "docs: land docs-follow-107")
    _git(repo, "update-ref", "refs/wuji/request-squash/orc/rwt-docs-follow-107", squash)
    team.save_wo({"wo": "docs-follow-107", "zone": "orc", "workspace": "rwt-docs-follow-107", "zone_boundary": boundary})
    calls = []

    def wuji(args, repo):
        calls.append(args)
        return {"change_id": "change-1", "commit": squash}

    ports.workflow = SimpleNamespace(codeteam_ccwuji=wuji, zit_lock=lambda *args: nullcontext())
    ports.commit_header = Mock(return_value=([develop, source], []))
    ports.history.would_merge = Mock(return_value=SimpleNamespace(clean=True))
    monkeypatch.setattr(documentation, "comment_only_squash", lambda *args: comment_only)
    ports.docs_seat_squash = partial(membership.docs_seat_squash, ports)
    ports.docs_queue = lambda: SimpleNamespace(note_docs_land=Mock())
    ports.output = Mock()
    ports.error = Mock()

    exit_code = None
    try:
        cmd_docs_land(ports, team, SimpleNamespace(wo="docs-follow-107"))
    except SystemExit as exc:
        exit_code = exc.code

    assert exit_code == expected_exit
    assert approved_commit(ports, team, KEY) == (None if expected_exit else squash)
    assert calls == expected_calls
    if expected_exit:
        path = team.dir / "withdrawn" / "change-1.json"
        assert path.exists()
        record = json.loads(path.read_text())
        assert (record["zone"], record["commit_id"]) == (KEY, squash)
        assert _git(repo, "for-each-ref", "--format=%(objectname)", "refs/archive/squash/change-1") == squash
    if shape == "orphan":
        lines = capsys.readouterr().err.splitlines()
        assert len(lines) == 1
        assert boundary in lines[0] and develop in lines[0]


@pytest.mark.parametrize("by", ["change", "commit"])
def test_land_change_lands_docs_request_squash(tmp_path, monkeypatch, by):
    ports, team, repo, folder, record_file, _ = _batch(tmp_path, monkeypatch, 0)
    record_file.unlink()
    _git(repo, "worktree", "remove", str(folder))
    _git(repo, "config", "user.name", "Test")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "checkout", "-b", "docs-work")
    (repo / "A").write_text("docs content\n")
    _git(repo, "add", "A")
    source = _git(repo, "rev-parse", "HEAD")
    _git(repo, "commit", "-m", f"docs request\n\nWuji-Change-Id: kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk\nWuji-Zone: orc\n"
         f"Wuji-Squash-Of: {source}\nWuji-Squash-Request: rwt-docs-follow-107")
    commit = _git(repo, "rev-parse", "HEAD")
    _git(repo, "update-ref", "refs/wuji/request-squash/orc/rwt-docs-follow-107", commit)
    ensure_ccwuji_repo(ports, team)
    assert _git(repo, "for-each-ref", "--format=%(refname)", "refs/wuji/squash/") == ""
    save_approval(ports, team, "docs:docs-follow-107", commit, "review", None)

    named = "kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk" if by == "change" else commit
    cmd_land_change(ports, team, SimpleNamespace(change=named))

    record = json.loads(ports.files.read_text(team.dir / LANDING_FILE))
    assert record["zone"] == "docs:docs-follow-107"
    assert record["commit"] == commit
    assert record["change_id"] == "kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk"
    assert _git(repo, "show", "refs/heads/integration:A") == "docs content"


@pytest.mark.parametrize("kind", ["retired", "landed", "code", "none"])
def test_approve_then_land_change_docs_request_squash_beside_paused_zone_squash(
    tmp_path, monkeypatch, capsys, kind
):
    ports, team, repo, folder, record_file, _ = _batch(tmp_path, monkeypatch, 0)
    record_file.unlink()
    _git(repo, "worktree", "remove", str(folder))
    _git(repo, "config", "user.name", "Test")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "checkout", "-b", "orc-work")
    (repo / "B").write_text("paused zone content\n")
    _git(repo, "add", "B")
    _git(repo, "commit", "-m", "orc squash\n\nWuji-Change-Id: zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz\nWuji-Zone: orc")
    paused = _git(repo, "rev-parse", "HEAD")
    _git(repo, "update-ref", "refs/wuji/squash/orc", paused)
    save_approval(ports, team, "orc", paused, "review", None)
    _git(repo, "checkout", "main")
    _git(repo, "checkout", "-b", "docs-work")
    (repo / "A").write_text("docs content\n")
    _git(repo, "add", "A")
    source = _git(repo, "rev-parse", "HEAD")
    change = "kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk"
    _git(repo, "commit", "-m", f"docs: land docs-follow-107\n\nWuji-Change-Id: {change}\nWuji-Zone: orc\n"
         f"Wuji-Squash-Of: {source}\nWuji-Squash-Request: rwt-docs-follow-107")
    commit = _git(repo, "rev-parse", "HEAD")
    _git(repo, "update-ref", "refs/wuji/request-squash/orc/rwt-docs-follow-107", commit)
    if kind != "none":
        rec = {"wo": "docs-follow-107", "zone": "orc", "workspace": "rwt-docs-follow-107"}
        if kind == "code":
            rec.update(goal="implement feature", done=["feature works"])
        suffix = "retired" if kind == "code" else kind
        (team.dir / "wo" / f"docs-follow-107.{suffix}.json").write_text(json.dumps(rec))
    ensure_ccwuji_repo(ports, team)
    team.notify = Mock()
    args = SimpleNamespace(change=change, commit=commit, with_fix=None)
    if kind in ("retired", "landed"):
        cmd_approve(ports, team, args)
        assert approved_commit(ports, team, KEY) == commit
        cmd_land_change(ports, team, SimpleNamespace(change=change))
        record = json.loads(ports.files.read_text(team.dir / LANDING_FILE))
        assert (record["zone"], record["commit"]) == (KEY, commit)
    else:
        with pytest.raises(SystemExit) as exc:
            cmd_approve(ports, team, args)
        assert exc.value.code == 5
        assert "no zone's squash out is at" in capsys.readouterr().err
        assert approved_commit(ports, team, KEY) is None
    assert _git(repo, "rev-parse", "refs/wuji/squash/orc") == paused
    assert approved_commit(ports, team, "orc") == paused


def test_accept_positions_records_docs_request_squash(tmp_path, monkeypatch):
    ports, team, repo, folder, record_file, _ = _batch(tmp_path, monkeypatch, 0)
    record_file.unlink()
    _git(repo, "worktree", "remove", str(folder))
    old = _git(repo, "rev-parse", "HEAD")
    (team.dir / guard.POSITIONS_FILE).write_text(json.dumps({"refs": {"refs/heads/main": old}}))
    (repo / "A").write_text("docs content\n")
    _git(repo, "add", "A")
    change = "kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk"
    _git(repo, "commit", "-m", f"docs: land docs-follow-107\n\nWuji-Change-Id: {change}\nWuji-Zone: orc\n"
         f"Wuji-Squash-Of: {old}\nWuji-Squash-Request: rwt-docs-follow-107")
    commit = _git(repo, "rev-parse", "HEAD")
    team.notify = Mock()
    ports.docs_queue = lambda: Mock()
    guard.cmd_accept_positions(ports, team, None)
    rows = published_rows(ports, team)
    assert [(row["change_id"], row["zone"], row["commit"]) for row in rows] == [(change, "orc", commit)]
    assert published_change(ports, team, change[:12]) == rows[0]
