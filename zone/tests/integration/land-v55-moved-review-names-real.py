import importlib
import os
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_moved_review_names_real", run=None)
no_seat = setup.no_seat
pytestmark = [pytest.mark.usefixtures("no_seat"),
              pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")]


@pytest.mark.parametrize("request_name,has_approval,expected", [
    pytest.param("new", True, "webchange of zone/web changed in the move onto main; review it: show webchange --since-approval; requests joined since the approval: new", id="joined"),
    pytest.param("old", True, "webchange of zone/web changed in the move onto main; review it: show webchange --since-approval; no request joined since the approval", id="same-requests"),
    pytest.param("new", False, "webchange of zone/web changed in the move onto main; review it: show webchange --since-approval; the requests joined since the approval are unknown", id="no-approval"),
])
def test_keep_moved_approval_names_joined_requests(tmp_path, monkeypatch, request_name, has_approval, expected):
    repo = tmp_path / "repo"
    repo.mkdir()
    git = setup.git_out
    git(repo, "init", "-q", "-b", "main")
    (repo / "file").write_text("base\n")
    git(repo, "add", "file")
    git(repo, "commit", "-qm", "base")
    base = git(repo, "rev-parse", "HEAD")
    (repo / "file").write_text("old\n")
    git(repo, "commit", "-qam", "old work", "-m", "Wuji-Request: rwt-old")
    old_source = git(repo, "rev-parse", "HEAD")
    old_tree = git(repo, "rev-parse", "HEAD^{tree}")
    approved = git(repo, "commit-tree", old_tree, "-p", base, "-m", f"squash\n\nWuji-Squash-Of: {old_source}")
    (repo / "file").write_text("new\n")
    git(repo, "commit", "-qam", "more work", "-m", f"Wuji-Request: rwt-{request_name}")
    new_source = git(repo, "rev-parse", "HEAD")
    new_tree = git(repo, "rev-parse", "HEAD^{tree}")
    commit = git(repo, "commit-tree", new_tree, "-p", base, "-m", f"squash\n\nWuji-Squash-Of: {new_source}")
    team = SimpleNamespace(repo=repo, dir=tmp_path, m={}, c=lambda key, default: default, notify=Mock())
    cl.save_approval(team, "web", approved, "review", None)
    monkeypatch.setattr(cl.codeteam_jj, "unchanged_since", lambda *args: False)
    move = SimpleNamespace(squash="changed", squash_commit=commit, conflicts={})

    cl.keep_moved_approval(team, "zone/web", move, "main", "webchange", approved if has_approval else None)

    team.notify.assert_called_once_with("Kong", "REQUEST", expected)
