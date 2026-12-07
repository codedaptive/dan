"""Landing operations against an isolated Wuji repository."""

import contextlib
import importlib.util
from pathlib import Path

import pytest

import codeteam_jj as layer

_spec = importlib.util.spec_from_file_location(
    "codeteam_ccwuji_landing_wuji", Path(__file__).resolve().parent / "test_codeteam_ccwuji_landing_wuji.py"
)
_helper = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_helper)


@pytest.fixture
def wuji(tmp_path, monkeypatch, ccwuji_sandbox):
    return _helper.wuji(tmp_path, monkeypatch, ccwuji_sandbox)


@pytest.fixture(scope="module")
def shared_wuji(ccwuji_module_sandbox):
    """The absent rows only read the repo (rework's refusal leaves just its empty ZIT lock file) and share this one
    build; the rows that write take `wuji`."""
    root, patch, sandbox = ccwuji_module_sandbox
    return _helper.wuji(root, patch, sandbox)


@pytest.mark.parametrize("scenario", ["joined", "moved", "conflicted"])
def test_join(wuji, scenario):
    repo, request, config, git, ccwuji = wuji
    saved = git(request, "git", "rev-parse", "HEAD")
    if scenario != "joined":
        other = repo.parent / "other-request"
        ccwuji(repo, "folder", "request", "a", "r2", str(other), "--paths", "a", "--actor", "test")
        if scenario == "moved":
            (other / "a/other").write_text("other work\n")
        else:
            (other / "a/file").write_text("other work\n")
        ccwuji(other, "save", "other work")
        ccwuji(other, "join")
    expected = {
        "joined": layer.JoinResult("joined", {}),
        "moved": layer.JoinResult("moved", {}),
        "conflicted": layer.JoinResult("conflicted", {saved: ("a/file",)}),
    }
    before = git(repo, "git", "rev-parse", "zone/a")
    assert layer.join(repo, request, "@-", "zone/a", config=config) == expected[scenario]
    if scenario == "joined":
        assert git(repo, "git", "rev-parse", "zone/a") == saved
    if scenario == "conflicted":
        assert git(repo, "git", "rev-parse", "zone/a") == before


@pytest.mark.parametrize("message", [pytest.param("review a", id="ordinary"), pytest.param("--json", id="json-flag")])
def test_squash(wuji, message):
    repo, request, config, git, ccwuji = wuji
    ccwuji(request, "join")
    result = layer.squash(repo, request, "main", "zone/a", message, config=config)
    assert result.conflicted is False
    assert result.commit_id == git(repo, "git", "rev-parse", "refs/wuji/squash/a")
    assert git(repo, "git", "log", "-1", "--format=%s", "refs/wuji/squash/a") == message
    assert result.change_id
    assert result.change_id == git(repo, "git", "log", "-1", "--format=%(trailers:key=Wuji-Change-Id,valueonly)",
                                   "refs/wuji/squash/a")
    assert git(repo, "git", "show", f"{result.commit_id}:a/file") == "request work"


@pytest.mark.parametrize("scenario", ["commit", "change-id", "change-prefix", "conflicted"])
def test_land(wuji, scenario):
    repo, request, config, git, ccwuji = wuji
    if scenario == "conflicted":
        other = repo.parent / "other-zone-request"
        ccwuji(repo, "folder", "request", "b", "r2", str(other), "--paths", "a", "--actor", "test")
        (other / "a/file").write_text("other work\n")
        ccwuji(other, "save", "other work")
        ccwuji(other, "join")
    ccwuji(request, "join")
    squash = ccwuji(repo, "squash", "a", "--message=review a", "--actor", "test")
    if scenario == "conflicted":
        other_squash = ccwuji(repo, "squash", "b", "--message=review b", "--actor", "test")
        ccwuji(repo, "land", squash["commit"], "--actor", "test")
        ccwuji(repo, "publish", "--no-push", "--actor", "codeteam-land")
        squash = other_squash
    revisions = {"change-id": squash["change_id"], "change-prefix": squash["change_id"][:8]}
    result = layer.land(repo, repo, "integration", revisions.get(scenario, squash["commit"]), "land a", config=config)
    if scenario == "conflicted":
        assert result == layer.Landing(False, None, ("a/file",), ())
    else:
        assert result.landed is True
        assert result.position == git(repo, "git", "rev-parse", "integration")
        assert result.conflicts == ()
        assert git(repo, "git", "show", "integration:a/file") == "request work"


@pytest.mark.parametrize("scenario", ["published", "resquash-unchanged", "conflicted",
                                      "current-stale", "current-at-origin"])
def test_move_zones(wuji, scenario):
    repo, request, config, git, ccwuji = wuji
    folders = {"zone/a": repo.parent / "zone-a"}
    ccwuji(repo, "folder", "zone", "a", str(folders["zone/a"]), "--actor", "test")
    approved = {}
    if scenario != "published":
        folders["zone/b"] = repo.parent / "zone-b"
        ccwuji(repo, "folder", "zone", "b", str(folders["zone/b"]), "--actor", "test")
        other = repo.parent / "b-request"
        path = "a" if scenario == "conflicted" else "b"
        ccwuji(repo, "folder", "request", "b", "r2", str(other), "--paths", path, "--actor", "test")
        (other / path / "file").write_text("b work\n")
        ccwuji(other, "save", "b work")
        b_commit = git(other, "git", "rev-parse", "HEAD")
        ccwuji(other, "join")
        if scenario in ("resquash-unchanged", "current-stale", "current-at-origin"):
            b_squash = ccwuji(repo, "squash", "b", "--message=review b", "--actor", "test")
            if scenario == "resquash-unchanged":
                approved["zone/b"] = b_squash["commit"]
    ccwuji(request, "join")
    squash = ccwuji(repo, "squash", "a", "--message=review a", "--actor", "test")
    ccwuji(repo, "land", squash["commit"], "--actor", "test")
    ccwuji(repo, "publish", "--no-push", "--actor", "test")
    if scenario in ("current-stale", "current-at-origin"):
        ccwuji(repo, "after-publish", "a", "--move", "b", "--actor", "test")
        assert git(repo, "git", "rev-parse", "refs/wuji/squash/b") == b_squash["commit"]
        if scenario == "current-at-origin":
            b_squash = ccwuji(repo, "squash", "b", "--message=review b", "--actor", "test")
            approved["zone/b"] = b_squash["commit"]
        answer = ccwuji(repo, "after-publish", "a", "--move", "b", "--actor", "test")
        assert "b" in answer["current"]
        assert git(repo, "git", "rev-parse", "refs/wuji/squash/b^") == git(
            repo, "git", "rev-parse", "main" if scenario == "current-at-origin" else "main^")
    result = layer.move_zones(repo, "main", folders, config=config, approved=approved, published="zone/a")
    assert result["zone/a"].status == "moved"
    assert result["zone/a"].squash is None
    if scenario in ("current-stale", "current-at-origin"):
        assert result["zone/b"].status == "moved"
        after = git(repo, "git", "rev-parse", "refs/wuji/squash/b")
        if scenario == "current-stale":
            assert result["zone/b"].squash == "pending"
            assert result["zone/b"].squash_commit == after
            assert after != b_squash["commit"]
            assert git(repo, "git", "rev-parse", f"{after}^") == git(repo, "git", "rev-parse", "main")
            assert git(repo, "git", "log", "-1", "--format=%(trailers:key=Wuji-Change-Id,valueonly)",
                       after) == b_squash["change_id"]
            assert git(repo, "git", "show", "-s", "--format=%s", after) == "review b"
        else:
            assert (result["zone/b"].squash, result["zone/b"].squash_commit) == (None, None)
            assert after == b_squash["commit"]
    if scenario == "resquash-unchanged":
        assert result["zone/b"].status == "moved"
        assert result["zone/b"].squash == "unchanged"
        assert result["zone/b"].squash_commit == git(repo, "git", "rev-parse", "refs/wuji/squash/b")
        assert git(repo, "git", "log", "-1", "--format=%(trailers:key=Wuji-Change-Id,valueonly)",
                   "refs/wuji/squash/b") == b_squash["change_id"]
        assert git(repo, "git", "show", "-s", "--format=%s", "refs/wuji/squash/b") == "review b"
    if scenario == "conflicted":
        assert result["zone/b"].status == "conflicted"
        assert result["zone/b"].conflicts == {b_commit: ("a/file",)}
        assert result["zone/b"].squash is None


def test_publish(wuji):
    repo, request, config, git, ccwuji = wuji
    ccwuji(request, "join")
    squash = ccwuji(repo, "squash", "a", "--message=review a", "--actor", "test")
    ccwuji(repo, "land", squash["commit"], "--actor", "test")
    base = git(repo, "git", "rev-parse", "main")
    target = git(repo, "git", "rev-parse", "integration")
    assert layer.publish(repo, "main", "integration", base, config=config) == target
    assert git(repo, "git", "rev-parse", "main") == target
    assert git(repo, "git", "--git-dir", str(repo.parent / "remote.git"), "rev-parse", "main") == target


def test_reset_integration(wuji):
    repo, request, config, git, ccwuji = wuji
    ccwuji(request, "join")
    squash = ccwuji(repo, "squash", "a", "--message=review a", "--actor", "test")
    ccwuji(repo, "land", squash["commit"], "--actor", "test")
    base = git(repo, "git", "rev-parse", "main")
    assert layer.reset_integration(repo, "integration", "main", config=config) == base
    assert git(repo, "git", "rev-parse", "integration") == base


def test_withdraw(wuji):
    repo, request, config, git, ccwuji = wuji
    ccwuji(request, "join")
    squash = ccwuji(repo, "squash", "a", "--message=review a", "--actor", "test")
    kept = []
    result = layer.withdraw(repo, request, "main", "zone/a", config=config, keep=kept.append)
    assert result == layer.Squash(squash["change_id"], squash["commit"], False)
    assert kept == [squash["commit"]]
    assert git(repo, "git", "for-each-ref", "--format=%(refname)", "refs/wuji/squash/a") == ""


@pytest.mark.parametrize("scenario", ["clean", "conflict", "partner-clean", "partner-conflict"])
def test_ccwuji_reader_contract_would_merge(wuji, scenario):
    repo, request, config, git, ccwuji = wuji
    if scenario != "clean":
        other = repo.parent / "other-zone-request"
        path = "b" if scenario == "partner-clean" else "a"
        ccwuji(repo, "folder", "request", "b", "r2", str(other), "--paths", path, "--actor", "test")
        (other / path / "file").write_text("other work\n")
        ccwuji(other, "save", "other work")
        ccwuji(other, "join")
    ccwuji(request, "join")
    ccwuji(repo, "squash", "a", "--message=review a", "--actor", "test")
    if scenario != "clean":
        ccwuji(repo, "squash", "b", "--message=review b", "--actor", "test")
    if scenario == "conflict":
        ccwuji(repo, "land", git(repo, "git", "rev-parse", "refs/wuji/squash/b"), "--actor", "test")
        ccwuji(repo, "publish", "--no-push", "--actor", "codeteam-land")
    commit = git(repo, "git", "rev-parse", "refs/wuji/squash/a")
    expected = layer.MergeCheck(False, ("a/file",)) if scenario in ("conflict", "partner-conflict") else layer.MergeCheck(True, ())
    if scenario.startswith("partner-"):
        partner = git(repo, "git", "rev-parse", "refs/wuji/squash/b")
        assert layer.would_merge(repo, "integration", commit, "review a", config=config, partners=(partner,)) == expected
    else:
        assert layer.would_merge(repo, "integration", commit, "review a", config=config) == expected


@pytest.mark.parametrize("scenario", ["squashed", "absent"])
def test_ccwuji_reader_contract_squash_out(request, scenario):
    repo, folder, config, git, ccwuji = request.getfixturevalue("shared_wuji" if scenario == "absent" else "wuji")
    expected = None
    if scenario == "squashed":
        ccwuji(folder, "join")
        ccwuji(repo, "squash", "a", "--message=a: first", "--actor", "test")
        expected = git(repo, "git", "log", "-1", "--format=%(trailers:key=Wuji-Change-Id,valueonly)",
                       "refs/wuji/squash/a")
        assert expected
    assert layer.squash_out(repo, folder, "main", "zone/a", config=config) == expected


@pytest.mark.parametrize("scenario", ["more-work", "relabel", "dash-message", "absent"])
def test_ccwuji_reader_contract_rework(request, scenario):
    repo, folder, config, git, ccwuji = request.getfixturevalue("shared_wuji" if scenario == "absent" else "wuji")
    if scenario == "absent":
        with pytest.raises(layer.JjError, match="zone zone/a has no squash to rework"):
            layer.rework(repo, folder, "main", "zone/a", config=config)
        return
    ccwuji(folder, "join")
    ccwuji(repo, "squash", "a", "--message=a: first", "--actor", "test")
    ref = "refs/wuji/squash/a"
    before = git(repo, "git", "rev-parse", ref)
    change = git(repo, "git", "log", "-1", "--format=%(trailers:key=Wuji-Change-Id,valueonly)", ref)
    assert change
    if scenario == "more-work":
        other = repo.parent / "more-work"
        ccwuji(repo, "folder", "request", "a", "r2", str(other), "--paths", "a", "--actor", "test")
        (other / "a/new-file").write_text("new work\n")
        ccwuji(other, "save", "more work")
        ccwuji(other, "join")
    message = {"relabel": "a: relabel", "dash-message": "-x relabel"}.get(scenario)
    result = layer.rework(repo, folder, "main", "zone/a", config=config, message=message,
                          lock=lambda path: contextlib.nullcontext())
    after = git(repo, "git", "rev-parse", ref)
    assert result == layer.Squash(change, after, False)
    assert git(repo, "git", "log", "-1", "--format=%(trailers:key=Wuji-Change-Id,valueonly)", ref) == change
    assert git(repo, "git", "log", "-1", "--format=%s", ref) == (message or "a: first")
    if scenario == "more-work":
        assert after != before
        assert git(repo, "git", "show", f"{after}:a/new-file") == "new work"
        # ccwuji writes its request lines and trailers after the caller's text; a rework that carried the old squash's
        # into the caller's text would stack a second request paragraph and a second trailer block.
        full = git(repo, "git", "log", "-1", "--format=%B", ref)
        paragraphs = full.split("\n\n")
        assert paragraphs[0] == "a: first"
        assert [p for p in paragraphs if p and all(line.startswith("- ") for line in p.splitlines())] == [
            "- r1: work\n- r2: more work"]
        assert full.count("Wuji-Change-Id:") == 1
