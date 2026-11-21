#!/opt/homebrew/bin/python3 -u
"""Runner move guards for v5.5 and v5.4 teams without a landing ref."""
import contextlib
import importlib.machinery
import importlib.util
import io
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest


_env_dir = tempfile.TemporaryDirectory(prefix="land-runner-env-")
os.environ["CODETEAM_QUEUE_DIR"] = str(Path(_env_dir.name) / "queue")
os.environ["SSH_AUTH_SOCK"] = str(Path(_env_dir.name) / "ssh-socket")
ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_v55_runner_unmoved", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)

NOT_MOVED = "not moved to v5.4: run migrate-v54"


@contextlib.contextmanager
def fixture(v55):
    with tempfile.TemporaryDirectory(prefix="land-runner-team-") as tmp:
        root = Path(tmp)
        manifest = root / "sample.toml"
        switch = "v55 = true\n" if v55 else ""
        manifest.write_text(f'repo = "{root / "repo"}"\nworktree_root = "{root / "team"}"\n'
                            f'[land]\norchestrator = "Skippy"\n{switch}')
        team = cl.Team(manifest)
        stderr = io.StringIO()
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(cl, "git", return_value=SimpleNamespace(returncode=1)))
            stack.enter_context(patch.object(cl, "drive_buildq_restart"))
            stack.enter_context(patch.object(cl, "runner_restart", return_value=False))
            stack.enter_context(patch.object(cl, "halted", return_value=False))
            stack.enter_context(patch.object(cl, "queue_maintenance", return_value=(0, 0)))
            stack.enter_context(patch.object(cl, "advance_queue", return_value=False))
            stack.enter_context(patch.object(cl.time, "time", return_value=10000))
            stack.enter_context(patch.object(cl.time, "sleep"))
            stack.enter_context(contextlib.redirect_stderr(stderr))
            yield team, stderr


@pytest.mark.parametrize("v55", [True, False], ids=["v55", "v54"])
def test_queue_run_without_landing_ref(v55):
    with fixture(v55) as (team, stderr):
        cl.cmd_queue_run(team, SimpleNamespace(once=True))
        if v55:
            cl.advance_queue.assert_called_once_with(team)
            assert NOT_MOVED not in stderr.getvalue(), stderr.getvalue()
            assert not (team.dir / "queue-run-not-moved.json").exists()
        else:
            assert NOT_MOVED in stderr.getvalue(), stderr.getvalue()
            cl.advance_queue.assert_not_called()
            cl.git.assert_called_once_with(team.repo, "rev-parse", "-q", "--verify",
                                           f"refs/heads/{team.landing}", check=False)


@pytest.mark.parametrize("v55", [True, False], ids=["v55", "v54"])
def test_recheck_ready_without_landing_ref(v55):
    with fixture(v55) as (team, stderr):
        with patch.object(cl, "read_recheck", return_value=[{"M": "T", "wo": "w"}]) as read, \
                patch.object(cl, "pending_recheck", return_value=0):
            result = cl.recheck_ready(team)
        if v55:
            read.assert_called_once_with(team)
            assert result == [{"M": "T", "wo": "w"}]
            assert NOT_MOVED not in stderr.getvalue(), stderr.getvalue()
            assert not (team.dir / "recheck-run-not-moved.json").exists()
        else:
            assert result is None
            read.assert_not_called()
            assert NOT_MOVED in stderr.getvalue(), stderr.getvalue()
            cl.git.assert_called_once_with(team.repo, "rev-parse", "-q", "--verify",
                                           f"refs/heads/{team.landing}", check=False)


@pytest.mark.parametrize("v55, unmoved", [(True, False), (False, True)], ids=["v55", "v54"])
def test_runner_unmoved_without_landing_ref(v55, unmoved):
    with fixture(v55) as (team, stderr):
        assert cl.runner_unmoved(team, "queue-run") is unmoved
        if v55:
            assert NOT_MOVED not in stderr.getvalue(), stderr.getvalue()
            assert not (team.dir / "queue-run-not-moved.json").exists()
        else:
            assert NOT_MOVED in stderr.getvalue(), stderr.getvalue()
            assert (team.dir / "queue-run-not-moved.json").exists()
            cl.git.assert_called_once_with(team.repo, "rev-parse", "-q", "--verify",
                                           f"refs/heads/{team.landing}", check=False)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
