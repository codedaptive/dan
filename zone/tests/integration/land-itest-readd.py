#!/opt/homebrew/bin/python3 -u
"""Recheck checkout recovers a deleted folder still registered as a real Git worktree (D371)."""
import contextlib
import importlib.machinery
import importlib.util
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
SEED = tempfile.TemporaryDirectory(prefix="land-itest-readd-seed-", dir=ROOT)
SEED_REPO = Path(SEED.name) / "repo"


def environment(home: Path) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
    env.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t",
               CODETEAM_QUEUE_DIR=str(home.parent / "build-queue"))
    return env


def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=repo, check=check, capture_output=True, text=True)


def build_seed(repo: Path) -> None:
    repo.mkdir()
    with patch.dict(os.environ, environment(Path(SEED.name) / "seed-home"), clear=True):
        git(repo, "init", "-q", "-b", "main")
        quiet_seed(repo)
        (repo / "f").write_text("1\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "one")
        (repo / "f").write_text("2\n")
        git(repo, "commit", "-qam", "two")


# The seed holds history only; register the deliberately missing worktree in each copy.
build_seed(SEED_REPO)
loader = importlib.machinery.SourceFileLoader("cl_itest_readd", str(ROOT / "bin" / "codeteam-land"))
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
        manifest = root / "sample.toml"
        manifest.write_text(f'repo = "{repo}"\nworktree_root = "{root / "team"}"\n[land]\nseed_index = false\n')
        with patch.dict(os.environ, environment(home), clear=True):
            yield SimpleNamespace(repo=repo, team=cl.Team(manifest))


def test_a_deleted_but_registered_itest_tree_is_checked_out_again():
    with fixture() as case:
        repo, team = case.repo, case.team
        first = git(repo, "rev-parse", "HEAD^").stdout.strip()
        target = git(repo, "rev-parse", "HEAD").stdout.strip()
        tree = team.dir / "itest"
        git(repo, "worktree", "add", "-q", "--detach", str(tree), first)
        shutil.rmtree(tree)  # This case created the tree; leave its Git registration to reproduce D371.
        plain = git(repo, "worktree", "add", "--detach", str(tree), target, check=False)
        assert plain.returncode and "already registered worktree" in plain.stderr, plain.stderr
        with patch.object(cl.codeteam_tm, "exclude"):
            assert cl.itest_checkout(team, target) == tree
        assert git(tree, "rev-parse", "HEAD").stdout.strip() == target
        assert (tree / "f").read_text() == "2\n"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
