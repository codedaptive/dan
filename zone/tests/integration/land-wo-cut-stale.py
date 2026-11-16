#!/opt/homebrew/bin/python3 -u
"""Work-order cutting joins actual Git ancestry, branch archives and worktree creation."""
import contextlib
import importlib.machinery
import importlib.util
import io
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests" / "integration"))
from quiet_seed import quiet_seed

ROOT = Path(__file__).resolve().parents[3]
LAND = str(ROOT / "bin" / "codeteam-land")
SEED = tempfile.TemporaryDirectory(prefix="land-wo-cut-seed-", dir=ROOT)
SEED_REPO = Path(SEED.name) / "repo"


def environment(home: Path) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
    env.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t",
               CODETEAM_SESSION="orc", CODETEAM_QUEUE_DIR=str(home.parent / "build-queue"))
    return env


def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=repo, check=check, capture_output=True, text=True)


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
loader = importlib.machinery.SourceFileLoader("cl_wo_cut_stale", LAND)
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
sys.modules[loader.name] = cl
with patch.dict(os.environ, environment(Path(SEED.name) / "load-home"), clear=True):
    loader.exec_module(cl)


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
