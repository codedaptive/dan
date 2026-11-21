#!/opt/homebrew/bin/python3 -u
"""Work-order cutting joins actual Git ancestry, branch archives and worktree creation."""
import contextlib
import importlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests" / "integration"))
from quiet_seed import quiet_seed

setup = importlib.import_module("land-v55-setup")

ROOT = Path(__file__).resolve().parents[3]
LAND = str(ROOT / "bin" / "codeteam-land")
SEED = tempfile.TemporaryDirectory(prefix="land-wo-cut-seed-", dir=ROOT)
SEED_REPO = Path(SEED.name) / "repo"


environment = partial(setup.environment, **setup.COMMITTER, CODETEAM_SESSION="orc")
git = setup.git


def build_seed(repo: Path) -> None:
    (repo / "A").mkdir(parents=True)
    (repo / "A" / "a.txt").write_text("a\n")
    with patch.dict(os.environ, environment(Path(SEED.name) / "seed-home"), clear=True):
        git(repo, "init", "-q", "-b", "main")
        quiet_seed(repo)
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "init")
        git(repo, "branch", "integration")
        git(repo, "branch", "landing")


# No request worktree registrations or hook paths are present in the copied seed.
build_seed(SEED_REPO)
cl = setup.load_entry("cl_wo_cut_stale", run=None, env=environment(Path(SEED.name) / "load-home"), clear=True, register=True)


@contextlib.contextmanager
def fixture():
    with tempfile.TemporaryDirectory(prefix="case-", dir=SEED.name) as tmp:
        root = Path(tmp)
        repo = root / "repo"
        shutil.copytree(SEED_REPO, repo)
        home = root / "home"
        home.mkdir()
        team_root = root / "team"
        manifest = root / "team.toml"
        manifest.write_text(f'''repo = "{repo}"
integration = "integration"
worktree_root = "{team_root}"
[[lanes]]
name = "A"
path = "A"
[land]
seed_index = false
codegraph = false
notify = "true"
bob_notify = "true"
''')
        with patch.dict(os.environ, environment(home), clear=True):
            yield SimpleNamespace(repo=repo, team_root=team_root, manifest=manifest)


def land(case: SimpleNamespace, *args: str) -> subprocess.CompletedProcess:
    stdout, stderr = io.StringIO(), io.StringIO()
    code = 0
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        try:
            cl.main([str(case.manifest), *args])
        except SystemExit as exc:
            assert exc.code is None or isinstance(exc.code, int)
            code = exc.code or 0
    return subprocess.CompletedProcess([LAND, str(case.manifest), *args], code, stdout.getvalue(), stderr.getvalue())


def test_cut_replaces_empty_leftover_git_branch_and_archives_it():
    with fixture() as case:
        git(case.repo, "branch", "wo/A/left", "integration")
        result = land(case, "wo-cut", "A", "left")
        assert result.returncode == 0, result.stdout + result.stderr
        assert (case.team_root / "wo" / "A" / "left").is_dir()
        assert git(case.repo, "rev-parse", "-q", "--verify", "refs/archive/wo/left", check=False).returncode == 0


def test_cut_refuses_leftover_git_branch_with_its_own_commits_and_preserves_it():
    with fixture() as case:
        git(case.repo, "branch", "wo/A/own", "integration")
        git(case.repo, "commit", "-q", "--allow-empty", "-m", "own work")
        tip = git(case.repo, "rev-parse", "main").stdout.strip()
        git(case.repo, "update-ref", "refs/heads/wo/A/own", tip)
        result = land(case, "wo-cut", "A", "own")
        assert result.returncode != 0 and "commits of its own" in result.stderr, result.stdout + result.stderr
        assert git(case.repo, "rev-parse", "-q", "--verify", "refs/heads/wo/A/own", check=False).returncode == 0


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
