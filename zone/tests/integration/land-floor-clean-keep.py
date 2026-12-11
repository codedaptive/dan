#!/opt/homebrew/bin/python3 -u
"""Real disk-floor shell/Git cleanup preserves ignored manifest inputs and removes build output (moot #3880)."""
import contextlib
import importlib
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
SEED = tempfile.TemporaryDirectory(prefix="land-floor-seed-", dir=ROOT)
SEED_REPO = Path(SEED.name) / "repo"


environment = partial(setup.environment, **setup.COMMITTER)


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


def build_seed(repo: Path) -> None:
    (repo / "tools" / "ne").mkdir(parents=True)
    (repo / "tools" / "ne" / "fetch.sh").write_text("x\n")
    (repo / ".gitignore").write_text("tools/ne/models/\nbuild/\n.codegraph/\n")
    with patch.dict(os.environ, environment(Path(SEED.name) / "seed-home"), clear=True):
        git(repo, "init", "-q", "-b", "main")
        quiet_seed(repo)
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "init")


build_seed(SEED_REPO)
cl = setup.load_entry("cl_floor", run=None, env=environment(Path(SEED.name) / "load-home"), clear=True, register=True)


@contextlib.contextmanager
def fixture():
    with tempfile.TemporaryDirectory(prefix="case-", dir=SEED.name) as tmp:
        root = Path(tmp)
        repo = root / "clone"
        shutil.copytree(SEED_REPO, repo)
        home = root / "home"
        home.mkdir()
        with patch.dict(os.environ, environment(home), clear=True):
            yield SimpleNamespace(repo=repo)


def test_ignored_keep_folder_survives_and_build_output_goes():
    with fixture() as case:
        repo = case.repo
        for f in ("tools/ne/models/config.json", "tools/ne/models/sub/w.bin", "build/o", ".codegraph/db"):
            (repo / f).parent.mkdir(parents=True, exist_ok=True)
            (repo / f).write_text("w\n")
        subprocess.run(cl.floor_clean_command(str(repo), ["tools/ne/models"]), shell=True, check=True)
        assert (repo / "tools/ne/models/config.json").exists()
        assert (repo / "tools/ne/models/sub/w.bin").exists()
        assert (repo / ".codegraph/db").exists()
        assert not (repo / "build").exists()
        assert (repo / "tools/ne/fetch.sh").exists()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
