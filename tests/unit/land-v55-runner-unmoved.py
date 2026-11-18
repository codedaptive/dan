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


def test_v55_queue_run_advances_without_move_notice():
    with fixture(True) as (team, stderr):
        cl.cmd_queue_run(team, SimpleNamespace(once=True))
        cl.advance_queue.assert_called_once_with(team)
        assert NOT_MOVED not in stderr.getvalue(), stderr.getvalue()
        assert not (team.dir / "queue-run-not-moved.json").exists()


def test_v55_recheck_ready_reads_pending_without_move_notice():
    with fixture(True) as (team, stderr):
        with patch.object(cl, "read_recheck", return_value=[{"M": "T", "wo": "w"}]) as read, \
                patch.object(cl, "pending_recheck", return_value=0):
            result = cl.recheck_ready(team)
        read.assert_called_once_with(team)
        assert result == [{"M": "T", "wo": "w"}]
        assert NOT_MOVED not in stderr.getvalue(), stderr.getvalue()
        assert not (team.dir / "recheck-run-not-moved.json").exists()


def test_v54_queue_run_refuses_missing_landing_ref():
    with fixture(False) as (team, stderr):
        cl.cmd_queue_run(team, SimpleNamespace(once=True))
        assert NOT_MOVED in stderr.getvalue(), stderr.getvalue()
        cl.advance_queue.assert_not_called()
        cl.git.assert_called_once_with(team.repo, "rev-parse", "-q", "--verify",
                                       f"refs/heads/{team.landing}", check=False)


def test_v54_recheck_ready_refuses_missing_landing_ref():
    with fixture(False) as (team, stderr):
        with patch.object(cl, "read_recheck") as read:
            result = cl.recheck_ready(team)
        assert result is None
        read.assert_not_called()
        assert NOT_MOVED in stderr.getvalue(), stderr.getvalue()
        cl.git.assert_called_once_with(team.repo, "rev-parse", "-q", "--verify",
                                       f"refs/heads/{team.landing}", check=False)


def test_v55_runner_unmoved_is_false_without_landing_ref():
    with fixture(True) as (team, stderr):
        assert cl.runner_unmoved(team, "queue-run") is False, "v5.5 must not require the v5.4 landing ref"
        assert NOT_MOVED not in stderr.getvalue(), stderr.getvalue()
        assert not (team.dir / "queue-run-not-moved.json").exists()


def test_v54_runner_unmoved_is_true_without_landing_ref():
    with fixture(False) as (team, stderr):
        assert cl.runner_unmoved(team, "queue-run") is True
        assert NOT_MOVED in stderr.getvalue(), stderr.getvalue()
        assert (team.dir / "queue-run-not-moved.json").exists()
        cl.git.assert_called_once_with(team.repo, "rev-parse", "-q", "--verify",
                                       f"refs/heads/{team.landing}", check=False)


if __name__ == "__main__":
    failed = 0
    for name, test in list(globals().items()):
        if name.startswith("test_") and callable(test):
            try:
                test()
                print(f"PASS {name}")
            except (Exception, SystemExit) as exc:
                failed += 1
                print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{failed} failed")
    sys.exit(bool(failed))
