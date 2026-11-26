"""Publishing moves clean live checkouts onto the published base and keeps dirty ones."""
import importlib
import os
import signal
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")

pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
                                reason="integration group only; run with CODETEAM_TEST_GROUP=integration")


@pytest.fixture
def promoted_checkout(tmp_path, monkeypatch):
    cl = setup.land_module(monkeypatch, tmp_path, "cl_promote_moves_live_checkout")
    with setup.v55_team(tmp_path, cl, land_extra='orchestrator = "Skippy"\n') as team:
        repo = team.repo
        monkeypatch.setenv("CODETEAM_MANIFEST", str(team.manifest))
        monkeypatch.setattr(cl, "HERE", repo / "bin")
        config = tmp_path / "jj.toml"
        config.write_text('[user]\nname = "Test"\nemail = "test@example.invalid"\n')
        monkeypatch.setenv("JJ_CONFIG", str(config))
        for path in ("bin/codeteam-land", "v2/bin/codeteam2", "v2/codeteam2/loop.py"):
            file = repo / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text("old\n")
        setup.git_out(repo, "add", ".")
        setup.git_out(repo, "commit", "-qm", "old tools")
        old = setup.git_out(repo, "rev-parse", "HEAD")
        (repo / "v2/codeteam2/loop.py").write_text("new\n")
        setup.git_out(repo, "add", ".")
        setup.git_out(repo, "commit", "-qm", "promoted tools")
        new = setup.git_out(repo, "rev-parse", "HEAD")

        def jj(*args):
            return subprocess.run(["jj", *args], cwd=repo, check=True, capture_output=True, text=True).stdout.strip()

        jj("git", "init", "--colocate")
        jj("new", old)
        team.notify = Mock()
        monkeypatch.setattr(cl.Team, "notify", Mock())
        monkeypatch.setattr(cl.os, "kill", Mock())
        real_run = subprocess.run
        starts = []

        def run(args, **kwargs):
            if Path(args[0]).name == "ps":
                return subprocess.CompletedProcess(args, 0, f"123 python3 {repo}/v2/bin/codeteam2 run {team.manifest}\n", "")
            if "ensure-loop" in args:
                starts.append((list(args), jj("log", "--no-graph", "-r", "@-", "-T", "commit_id")))
                return subprocess.CompletedProcess(args, 0, "", "")
            return real_run(args, **kwargs)

        monkeypatch.setattr(cl.subprocess, "run", run)
        yield SimpleNamespace(cl=cl, team=team, repo=repo, old=old, new=new, jj=jj, starts=starts)


@pytest.mark.parametrize("first_publish", [False, True], ids=["old-base", "first-publish"])
def test_promote_moves_clean_checkout_before_loop_restart(promoted_checkout, first_publish):
    case = promoted_checkout
    case.cl.move_live_checkout(case.team, None if first_publish else case.old, case.new)
    assert case.starts == [([str(case.repo / "v2/bin/codeteam2"), "ensure-loop", str(case.team.manifest)], case.new)]
    case.cl.os.kill.assert_called_once_with(123, signal.SIGTERM)
    assert case.jj("log", "--no-graph", "-r", "@-", "-T", "commit_id") == case.new
    assert case.jj("diff", "--summary") == ""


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


def test_promote_moves_clean_git_product_checkout(tmp_path, monkeypatch):
    cl = setup.land_module(monkeypatch, tmp_path, "cl_promote_git_product")
    with setup.v55_team(tmp_path, cl, land_extra='orchestrator = "Skippy"\n') as team:
        monkeypatch.setenv("CODETEAM_MANIFEST", str(team.manifest))
        monkeypatch.setattr(cl, "HERE", tmp_path / "other-checkout" / "bin")
        team.notify = Mock()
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
