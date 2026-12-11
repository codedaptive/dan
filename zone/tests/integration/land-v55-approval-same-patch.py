"""An approval carries to a new commit only when the squash's own patch is the approved commit's (SPEC v5.5 §7 step 4)."""
import importlib
import os
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_approval_same_patch", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


@pytest.fixture
def squashes(tmp_path, monkeypatch):
    """A real repo: approved changes line 5 of app/file; moved is that change onto a parent that added lines above
    it; added is moved with a new file in the same commit. ccwuji's rereview answer is faked: the same patch for moved
    only. Every commit counts as made after the approval."""
    repo = tmp_path / "repo"
    repo.mkdir()
    setup.git_out(repo, "init", "-q", "-b", "main")
    lines = [f"line {n}\n" for n in range(1, 11)]
    (repo / "app").mkdir()
    (repo / "app/file").write_text("".join(lines))
    setup.git_out(repo, "add", "-A")
    setup.git_out(repo, "commit", "-q", "-m", "base")
    setup.git_out(repo, "checkout", "-q", "-b", "zone")
    (repo / "app/file").write_text("".join(lines[:4] + ["line 5 changed\n"] + lines[5:]))
    setup.git_out(repo, "commit", "-q", "-am", "approved")
    approved = setup.git_out(repo, "rev-parse", "HEAD")
    setup.git_out(repo, "checkout", "-q", "main")
    (repo / "app/file").write_text("top 1\ntop 2\ntop 3\n" + "".join(lines))
    setup.git_out(repo, "commit", "-q", "-am", "new parent")
    setup.git_out(repo, "cherry-pick", approved)
    moved = setup.git_out(repo, "rev-parse", "HEAD")
    (repo / "app/new").write_text("added work\n")
    setup.git_out(repo, "add", "-A")
    setup.git_out(repo, "commit", "-q", "--amend", "-m", "approved, with added work")
    added = setup.git_out(repo, "rev-parse", "HEAD")
    monkeypatch.setattr(cl.codeteam_jj, "unchanged_since", lambda cwd, change, approved_: change == moved)
    monkeypatch.setattr(cl, "commit_times", lambda team, commits: {commit: 2_000_000_000 for commit in commits})
    team = SimpleNamespace(repo=repo, dir=tmp_path, m={}, c=lambda key, default: default, notify=Mock())
    cl.save_approval(team, "app", approved, "review", None)
    return team, {"approved": approved, "moved": moved, "added": added}


@pytest.mark.parametrize("current, kept, code", [
    pytest.param("moved", ("re-record", "approved"), None, id="same-own-patch"),
    pytest.param("added", None, 3, id="added-file"),
])
def test_check_landing_approval(squashes, current, kept, code):
    team, commits = squashes
    approved, commit = commits["approved"], commits[current]
    assert cl.kept_approval(team, "app", approved, commit) == (kept and (kept[0], commits[kept[1]]))
    assert (cl.standing_approval(team, "app", commit) or {}).get("commit_id") == (approved if kept else None)
    exit_code = None
    try:
        cl.check_landing_approval(team, "short", "chg", "app", commit)
    except SystemExit as exc:
        exit_code = exc.code
    assert exit_code == code
    record = cl.approval_record(team, "app", commit) or {}
    if code is None:
        assert (record.get("commit_id"), record.get("how"), record.get("previous")) == (commit, "re-record", approved)
        team.notify.assert_not_called()
        return
    assert record.get("commit_id") == approved
    assert cl.approval_record(team, "app", approved)["how"] == "review"
    (_, kind, text), _ = team.notify.call_args
    assert kind == "REQUEST" and "show chg --since-approval" in text


@pytest.mark.parametrize("current, saved", [
    pytest.param("moved", "moved", id="unchanged-same-own-patch"),
    pytest.param("added", "approved", id="unchanged-but-added-file"),
])
def test_report_moved_zone(squashes, current, saved):
    team, commits = squashes
    move = SimpleNamespace(status="moved", squash="unchanged", squash_commit=commits[current], conflicts={})
    cl.report_moved_zone(team, "zone/app", move, "main", "chg", commits["approved"])
    assert cl.approval_record(team, "app", commits[current])["commit_id"] == commits[saved]


@pytest.mark.parametrize("squash", ["unchanged", "changed"])
def test_report_moved_zone_pending_asks_nobody(squashes, squash):
    team, commits = squashes
    move = SimpleNamespace(status="moved", squash=squash, squash_commit=commits["added"], conflicts={})
    cl.report_moved_zone(team, "zone/app", move, "main", "chg", None)
    team.notify.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
