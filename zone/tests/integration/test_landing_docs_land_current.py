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
    "ref_commit, prior, comment_only, waiting, expected_exit, approved, refusal, expected_calls",
    [
        pytest.param("commit-2", None, True, False, 5, None, f"{KEY}'s squash moved from commit-1 to commit-2",
                     [SQUASH], id="moved"),
        pytest.param("commit-1", None, True, False, None, "commit-1", None, [SQUASH], id="current"),
        pytest.param("commit-1", "commit-0", False, False, 5, None, None,
                     [SQUASH, ["withdraw", "orc", "--only", "rwt-docs-follow-107"]], id="refused-drops-approval"),
        pytest.param("commit-1", None, False, False, 5, None, None,
                     [SQUASH, ["withdraw", "orc", "--only", "rwt-docs-follow-107"]], id="refused-no-approval"),
        pytest.param("commit-1", None, False, True, 5, None, "land-verdict change-1",
                     [SQUASH], id="refused-on-integration"),
    ],
)
def test_docs_land_approves_only_the_current_squash(
    landing_case, monkeypatch, capsys, ref_commit, prior, comment_only, waiting, expected_exit, approved, refusal,
    expected_calls
):
    ports, team = landing_case
    ports.proc.programs["git"] = lambda call: (0, Result({"merge-base": 1, "update-ref": 0}[call.argv[1]]))
    team.save_wo({"wo": "docs-follow-107", "zone": "orc", "workspace": "rwt-docs-follow-107", "zone_boundary": "base"})
    if prior:
        save_approval(ports, team, KEY, prior, "docs-seat", None)
    if waiting:
        team.save_record(team.dir / LANDING_FILE, dict(change_id="change-1"))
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
    if waiting:
        assert not ports.files.exists(team.dir / "withdrawn" / "change-1.json")
    elif not comment_only:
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
    if shape == "orphan":
        save_approval(ports, team, KEY, base, "docs-seat", None)
        assert approved_commit(ports, team, KEY) == base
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
    team.save_wo({"wo": "docs-follow-107", "zone": "orc", "workspace": "rwt-docs-follow-107"})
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


@pytest.mark.parametrize("kind", [
    pytest.param("live", id="live"),
    pytest.param("retired", id="retired"),
    pytest.param("landed", id="landed"),
    pytest.param("code", id="code"),
    pytest.param("none", id="none"),
])
def test_approve_then_land_change_docs_request_squash_beside_whole_zone_squash(
    tmp_path, monkeypatch, capsys, kind
):
    ports, team, repo, folder, record_file, _ = _batch(tmp_path, monkeypatch, 0)
    record_file.unlink()
    _git(repo, "worktree", "remove", str(folder))
    _git(repo, "config", "user.name", "Test")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "checkout", "-b", "orc-work")
    (repo / "B").write_text("whole zone content\n")
    _git(repo, "add", "B")
    _git(repo, "commit", "-m", "orc squash\n\nWuji-Change-Id: zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz\nWuji-Zone: orc")
    whole = _git(repo, "rev-parse", "HEAD")
    _git(repo, "update-ref", "refs/wuji/squash/orc", whole)
    save_approval(ports, team, "orc", whole, "review", None)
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
        if kind in ("live", "code"):
            team.save_wo(rec)
        else:
            team.wo_file("docs-follow-107").with_suffix(f".{kind}.json").write_text(json.dumps(rec))
    ensure_ccwuji_repo(ports, team)
    team.notify = Mock()
    args = SimpleNamespace(change=change, commit=commit, with_fix=None)
    if kind == "live":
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
        with pytest.raises(SystemExit) as exc:
            cmd_land_change(ports, team, SimpleNamespace(change=change))
        assert exc.value.code == 5
        assert not ports.files.exists(team.dir / LANDING_FILE)
    assert _git(repo, "rev-parse", "refs/wuji/squash/orc") == whole
    assert approved_commit(ports, team, "orc") == whole


@pytest.mark.parametrize("kind, check", [
    pytest.param("docs-cut", None, id="docs-cut"),
    pytest.param("docs-cut", "matching-ref", id="docs-cut-matching-ref"),
    pytest.param("docs-cut", "approval", id="docs-cut-approval"),
    pytest.param("docs-cut", "other-ref", id="docs-cut-other-ref"),
    pytest.param("code-cut", None, id="code-cut"),
])
def test_accept_positions_records_docs_request_squash(tmp_path, monkeypatch, kind, check):
    ports, team, repo, folder, record_file, _ = _batch(tmp_path, monkeypatch, 0)
    rec = {"wo": "docs-follow-107", "zone": "orc", "workspace": "rwt-docs-follow-107"}
    if kind == "code-cut":
        rec.update(goal="implement feature", done=["feature works"])
    team.save_wo(rec)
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
    matching = "refs/wuji/request-squash/orc/rwt-docs-follow-107"
    other = "refs/wuji/request-squash/orc/rwt-docs-follow-108"
    if check:
        _git(repo, "update-ref", matching, commit)
        _git(repo, "update-ref", other, old)
        save_approval(ports, team, KEY, commit, "review", None)
    team.notify = Mock()
    queue = Mock()
    ports.docs_queue = lambda: queue
    guard.cmd_accept_positions(ports, team, None)
    rows = published_rows(ports, team)
    assert [(row["change_id"], row["zone"], row["commit"]) for row in rows] == [(change, "orc", commit)]
    assert published_change(ports, team, change[:12]) == rows[0]
    if kind == "docs-cut":
        queue.record_docs_landed.assert_called_once_with(team.root, change, commit)
        queue.append_docs_job.assert_not_called()
    else:
        queue.append_docs_job.assert_called_once()
        queue.record_docs_landed.assert_not_called()
    if check == "matching-ref":
        assert _git(repo, "for-each-ref", "--format=%(objectname)", matching) == ""
    elif check == "approval":
        approval = json.loads((team.dir / "approvals" / f"{commit}.json").read_text())
        assert approval.get("published") is True
        assert approved_commit(ports, team, KEY) is None
    elif check == "other-ref":
        assert _git(repo, "rev-parse", other) == old
