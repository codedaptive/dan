#!/opt/homebrew/bin/python3 -u
"""Recheck checkout recovers a deleted folder still registered as a real Git worktree (D371)."""
import contextlib
import importlib
import os
import shutil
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
SEED = tempfile.TemporaryDirectory(prefix="land-itest-readd-seed-", dir=ROOT)
SEED_REPO = Path(SEED.name) / "repo"


environment = partial(setup.environment, **setup.COMMITTER)
git = setup.git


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
cl = setup.load_entry("cl_itest_readd", run=None, env=environment(Path(SEED.name) / "load-home"), clear=True, register=True)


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
