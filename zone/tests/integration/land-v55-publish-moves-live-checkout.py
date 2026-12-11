"""Finishing a publish Wuji has made moves the live checkout before restarting its loops."""
import importlib
import os
from pathlib import Path
import signal
import subprocess
import sys
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
                                reason="integration group only; run with CODETEAM_TEST_GROUP=integration")


@pytest.mark.parametrize("case", ["docs-only", "v2", "session", "v2-rename-out", "dirty", "dirty-v2"])
def test_publish_moves_live_checkout_and_restarts_only_when_loop_code_changed(tmp_path, monkeypatch, case):
    cl = setup.land_module(monkeypatch, tmp_path, "cl_publish_moves_live_checkout")
    with setup.v55_team(tmp_path, cl, land_extra='orchestrator = "Skippy"\nhistory = "ccwuji"\n') as team:
        repo = team.repo
        monkeypatch.setenv("CODETEAM_MANIFEST", str(team.manifest))
        monkeypatch.setattr(cl, "HERE", tmp_path / "other-checkout" / "bin")
        program = repo / "v2/bin/codeteam2"
        program.parent.mkdir(parents=True)
        program.write_text("scratch loop\n")
        if case == "v2-rename-out":
            loop = repo / "v2/codeteam2/loop.py"
            loop.parent.mkdir(parents=True)
            loop.write_text("unchanged loop\n")
        setup.git_out(repo, "add", ".")
        setup.git_out(repo, "commit", "-qm", "old checkout")
        old = setup.git_out(repo, "rev-parse", "HEAD")
        setup.git_out(repo, "checkout", "-q", "--detach", old)
        changed = "docs/notes.md" if case == "docs-only" else "app/published.txt"
        (repo / changed).parent.mkdir(parents=True, exist_ok=True)
        (repo / changed).write_text("published\n")
        if case == "session":
            session = repo / "bin/land_v55/session/loop.py"
            session.parent.mkdir(parents=True)
            session.write_text("updated session\n")
        if case in ("v2", "dirty-v2"):
            loop = repo / "v2/codeteam2/loop.py"
            loop.parent.mkdir(parents=True)
            loop.write_text("updated loop\n")
        if case == "v2-rename-out":
            (repo / "share").mkdir(exist_ok=True)
            (repo / "v2/codeteam2/loop.py").rename(repo / "share/loop.py")
        setup.git_out(repo, "add", "-A")
        setup.git_out(repo, "commit", "-qm", "landed change")
        new = setup.git_out(repo, "rev-parse", "HEAD")
        setup.git_out(repo, "branch", "-f", "integration", new)
        setup.git_out(repo, "checkout", "-q", "--detach", old)
        cl.record_positions(team, {"refs/heads/main": old, "refs/heads/integration": new}, "fixture")
        (team.dir / cl.LANDING_FILE).write_text("{}")
        rec = {"change_id": "landed-change", "zone": "app", "commit": new, "position": new,
               "base": old, "changed": [changed] + (["bin/land_v55/session/loop.py"] if case == "session" else [])}
        team.notify = Mock()
        monkeypatch.setattr(cl.Team, "notify", Mock())
        monkeypatch.setattr(cl.os, "kill", Mock())
        real_run = subprocess.run
        starts = []

        def run(args, **kwargs):
            if Path(args[0]).name == "ps":
                return subprocess.CompletedProcess(args, 0, f"123 python3 {program} run {team.manifest}\n", "")
            if "ensure-loop" in args:
                starts.append((list(args), setup.git_out(repo, "rev-parse", "HEAD")))
                return subprocess.CompletedProcess(args, 0, "", "")
            return real_run(args, **kwargs)

        monkeypatch.setattr(cl.subprocess, "run", run)
        if case in ("dirty", "dirty-v2"):
            (repo / "app/a.txt").write_text("uncommitted edit\n")

        setup.git_out(repo, "branch", "-f", "main", new)

        cl.publish_landing(team, "landed-change", rec, repo, published=new)

        assert setup.git_out(repo, "rev-parse", "HEAD") == (old if case in ("dirty", "dirty-v2") else new)
        if case in ("dirty", "dirty-v2"):
            assert (repo / "app/a.txt").read_text() == "uncommitted edit\n"
            assert starts == []
            cl.os.kill.assert_not_called()
            team.notify.assert_called_once()
            recipient, kind, text = team.notify.call_args.args
            assert (recipient, kind) == ("Skippy", "NOTE")
            assert "app/a.txt" in text.split()
            assert ("codeteam2" in text.split()) == (case == "dirty-v2")
        elif case == "docs-only":
            assert starts == []
            cl.os.kill.assert_not_called()
        else:
            assert starts == [([str(program), "ensure-loop", str(team.manifest)], new)]
            cl.os.kill.assert_called_once_with(123, signal.SIGTERM)


def test_publish_release_team_leaves_live_checkout(tmp_path, monkeypatch):
    cl = setup.land_module(monkeypatch, tmp_path, "cl_publish_release_team")
    with setup.v55_team(tmp_path, cl, land_extra='release = true\nnotify = "true"\n') as team:
        repo = team.repo
        old = setup.git_out(repo, "rev-parse", "HEAD")
        setup.git_out(repo, "checkout", "-q", "--detach", old)
        (repo / "app/a.txt").write_text("published\n")
        setup.git_out(repo, "add", "app/a.txt")
        setup.git_out(repo, "commit", "-qm", "published")
        new = setup.git_out(repo, "rev-parse", "HEAD")
        setup.git_out(repo, "branch", "-f", "integration", new)
        setup.git_out(repo, "checkout", "-q", "--detach", old)
        cl.record_positions(team, {"refs/heads/main": old, "refs/heads/integration": new}, "fixture")
        (team.dir / cl.LANDING_FILE).write_text("{}")
        rec = {"change_id": "landed-change", "zone": "app", "commit": new, "position": new,
               "base": old, "changed": ["app/a.txt"]}
        setup.git_out(repo, "branch", "-f", "main", new)
        cl.publish_landing(team, "landed-change", rec, repo, published=new)
        assert setup.git_out(repo, "rev-parse", "refs/heads/main") == new
        assert setup.git_out(repo, "rev-parse", "HEAD") == old


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
