#!/opt/homebrew/bin/python3 -u
"""Real disk-floor shell/Git cleanup preserves ignored manifest inputs and removes build output (moot #3880)."""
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
SEED = tempfile.TemporaryDirectory(prefix="land-floor-seed-", dir=ROOT)
SEED_REPO = Path(SEED.name) / "repo"


def environment(home: Path) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
    env.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t",
               CODETEAM_QUEUE_DIR=str(home.parent / "build-queue"))
    return env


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
loader = importlib.machinery.SourceFileLoader("cl_floor", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
sys.modules[loader.name] = cl
with patch.dict(os.environ, environment(Path(SEED.name) / "load-home"), clear=True):
    loader.exec_module(cl)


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
