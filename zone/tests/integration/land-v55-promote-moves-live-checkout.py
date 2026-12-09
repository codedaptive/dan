"""Publishing moves clean live checkouts onto the published base and keeps dirty ones."""
import importlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")
live = importlib.import_module("land-v55-live-checkout-setup")
promoted_checkout = live.promoted_checkout

pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
                                reason="integration group only; run with CODETEAM_TEST_GROUP=integration")


@pytest.mark.parametrize("first_publish", [False, True], ids=["old-base", "first-publish"])
def test_promote_moves_clean_checkout_before_loop_restart(promoted_checkout, first_publish):
    case = promoted_checkout
    case.cl.move_live_checkout(case.team, None if first_publish else case.old, case.new)
    assert case.starts == [([str(case.repo / "v2/bin/codeteam2"), "ensure-loop", str(case.team.manifest)], case.new)]
    case.cl.os.kill.assert_called_once_with(123, signal.SIGTERM)
    assert case.jj("log", "--no-graph", "-r", "@-", "-T", "commit_id") == case.new
    assert case.jj("diff", "--summary") == ""


@pytest.mark.parametrize("promoted_checkout", ["buildq"], indirect=True)
def test_promote_requests_buildq_restart(promoted_checkout):
    case = promoted_checkout
    case.cl.move_live_checkout(case.team, case.old, case.new)
    assert case.jj("log", "--no-graph", "-r", "@-", "-T", "commit_id") == case.new
    assert case.jj("diff", "--summary") == ""
    request = Path(os.environ["CODETEAM_QUEUE_DIR"]).parent / "restart/buildq.json"
    assert request.exists()
    data = json.loads(request.read_text())
    assert data["tip"] == case.new
    assert "share/codeteam_job_port.py" in data["files"]


def test_promote_keeps_dirty_checkout_and_notes_paths(promoted_checkout):
    case = promoted_checkout
    (case.repo / "app/a.txt").write_text("uncommitted edit\n")
    (case.repo / "new-file.txt").write_text("uncommitted addition\n")
    case.cl.move_live_checkout(case.team, case.old, case.new)
    assert case.jj("log", "--no-graph", "-r", "@-", "-T", "commit_id") == case.old
    assert (case.repo / "app/a.txt").read_text() == "uncommitted edit\n"
    assert (case.repo / "new-file.txt").read_text() == "uncommitted addition\n"
    assert case.starts == []
    case.cl.os.kill.assert_not_called()
    case.team.notify.assert_called_once()
    recipient, kind, text = case.team.notify.call_args.args
    assert (recipient, kind) == ("Skippy", "NOTE")
    assert "app/a.txt" in text.split()
    assert "new-file.txt" in text.split()


@pytest.mark.parametrize("history", ["git-only", "ccwuji"])
def test_promote_moves_clean_git_product_checkout(tmp_path, monkeypatch, history):
    cl = setup.land_module(monkeypatch, tmp_path, "cl_promote_git_product")
    land_extra = 'orchestrator = "Skippy"\n' + ('history = "ccwuji"\n' if history == "ccwuji" else "")
    with setup.v55_team(tmp_path, cl, land_extra=land_extra) as team:
        monkeypatch.setenv("CODETEAM_MANIFEST", str(team.manifest))
        monkeypatch.setattr(cl, "HERE", tmp_path / "other-checkout" / "bin")
        team.notify = Mock()
        if history == "ccwuji":
            config = tmp_path / "jj.toml"
            config.write_text('[user]\nname = "Test"\nemail = "test@example.invalid"\n')
            monkeypatch.setenv("JJ_CONFIG", str(config))
            subprocess.run(["jj", "git", "init", "--colocate"], cwd=team.repo, check=True, capture_output=True)
        old = setup.git_out(team.repo, "rev-parse", "HEAD")
        (team.repo / "app/a.txt").write_text("promoted\n")
        setup.git_out(team.repo, "add", ".")
        setup.git_out(team.repo, "commit", "-qm", "promoted product")
        new = setup.git_out(team.repo, "rev-parse", "HEAD")
        setup.git_out(team.repo, "checkout", "--detach", old)

        cl.move_live_checkout(team, old, new)

        assert setup.git_out(team.repo, "rev-parse", "HEAD") == new
        assert setup.git(team.repo, "symbolic-ref", "-q", "HEAD", check=False).returncode != 0
        team.notify.assert_not_called()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
