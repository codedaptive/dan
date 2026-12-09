"""Rework and approval evidence after a squash has landed in ccwuji."""
import importlib
import json
import os
import shutil
from types import SimpleNamespace

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_ccwuji_rework_after_land", run=None)
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


def test_unapproved_members_reworked_after_land(ccwuji_sandbox, tmp_path, monkeypatch):
    cfg, command, ccwuji, make_repo = ccwuji_sandbox
    monkeypatch.setattr(cl.codeteam_jj, "CCWUJI", shutil.which("ccwuji"))
    repo = make_repo("Test", ["app"], ["integration", "zone/app"], remote="origin.git")
    command(repo, "git", "config", "user.name", "Test")
    command(repo, "git", "config", "user.email", "test@example.invalid")
    cl.codeteam_jj.setup_repo(repo, config=cfg, base="main", integration="integration",
                              zones={"app": ["app"]}, runs_ccjin=False)
    team = SimpleNamespace(dir=tmp_path, repo=repo, integration="integration")

    request = tmp_path / "request-first"
    ccwuji(repo, "folder", "request", "app", "first", str(request), "--paths", "app", "--actor", "test")
    (request / "app/file").write_text("first\n")
    ccwuji(request, "save", "first")
    ccwuji(request, "join")
    first = ccwuji(repo, "squash", "app", "--message=first", "--actor", "test")
    cl.add_evidence(team, "approval", first["commit"], cfg)
    ccwuji(repo, "land", first["commit"], "--actor", "test")

    request = tmp_path / "request-rework"
    ccwuji(repo, "folder", "request", "app", "rework", str(request), "--paths", "app", "--actor", "test")
    (request / "app/file").write_text("reworked\n")
    ccwuji(request, "save", "rework")
    ccwuji(request, "join")
    second = ccwuji(repo, "squash", "app", "--message=rework", "--actor", "test")
    assert second["change_id"] == first["change_id"]
    assert second["commit"] != first["commit"]
    cl.add_evidence(team, "approval", second["commit"], cfg)
    cl.add_evidence(team, "approval", first["commit"], cfg)
    evidence = ccwuji(repo, "evidence", "list", second["commit"], "--actor", cl.codeteam_jj.ACTOR)
    assert evidence["ok"] is True
    assert "approval" in json.dumps(evidence)

    cl.save_approval(team, "app", first["commit"], "review", None)
    cl.save_approval(team, "app", second["commit"], "review", first["commit"])
    member = {"change_id": first["change_id"], "zone": "app", "commit": first["commit"]}
    assert cl.unapproved_members(team, member) == [member]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
