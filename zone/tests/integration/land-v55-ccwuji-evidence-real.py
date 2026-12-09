"""Land evidence recorded by the installed ccwuji in a scratch repository."""
import importlib
import os
import shutil
import sys
from types import SimpleNamespace

import pytest


cl = importlib.import_module("land-v55-setup").load_entry("cl_ccwuji_evidence_real", run=None)
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


@pytest.mark.parametrize("name, at_g8", [("g7-passed", False), ("comments-only", False), ("g7-no-new-failure", True)],
                         ids=["g7-passed", "comments-only", "no-new-failure-at-g8"])
def test_add_evidence_real(ccwuji_sandbox, monkeypatch, name, at_g8):
    cfg, command, ccwuji, make_repo = ccwuji_sandbox
    monkeypatch.setattr(cl.codeteam_jj, "CCWUJI", shutil.which("ccwuji"))
    repo = make_repo("Test", ["app"], ["integration"], remote="origin.git")
    cl.codeteam_jj.setup_repo(repo, config=cfg, base="main", integration="integration",
                              zones={"app": ["app"]}, runs_ccjin=False)
    commit = command(repo, "git", "rev-parse", "integration")
    team = SimpleNamespace(repo=repo, integration="integration")

    if not at_g8:
        cl.add_evidence(team, name, commit, cfg)
    else:
        command(repo, "git", "config", "user.name", "Test")
        command(repo, "git", "config", "user.email", "test@example.invalid")
        monkeypatch.setattr(cl.codeteam_jj, "history", lambda: "ccwuji")
        monkeypatch.setattr(cl, "runs_ccjin", lambda team: False)
        cl.record_publish_evidence(team, {"change_id": "A", "zone": "app"}, cfg, False, False, no_new_failure=True)

    result = ccwuji(repo, "evidence", "list", commit, "--actor", cl.codeteam_jj.ACTOR)
    assert result["ok"] is True
    assert [record["name"] for record in result["records"]] == [name]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
