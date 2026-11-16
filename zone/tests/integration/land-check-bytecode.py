#!/opt/homebrew/bin/python3 -u
"""Real land-check/Git checkout removes bytecode caches, preserves kept inputs, and suppresses new caches (D367)."""
import contextlib
import hashlib
import importlib.machinery
import importlib.util
import json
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
SEED = tempfile.TemporaryDirectory(prefix="land-check-bytecode-seed-", dir=ROOT)
SEED_REPO = Path(SEED.name) / "repo"


def environment(home: Path) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
    env.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t",
               CODETEAM_QUEUE_DIR=str(home.parent / "build-queue"))
    return env


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True).stdout.strip()


def build_seed(repo: Path) -> None:
    repo.mkdir()
    with patch.dict(os.environ, environment(Path(SEED.name) / "seed-home"), clear=True):
        git(repo, "init", "-q", "-b", "main")
        quiet_seed(repo)
        (repo / ".gitignore").write_text("__pycache__/\n*.pyc\ncargo-target/\nweights/\n")
        (repo / "pkg").mkdir()
        (repo / "pkg" / "__init__.py").write_text("")
        (repo / "pkg" / "a.py").write_text("X = 1\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "base")


build_seed(SEED_REPO)
loader = importlib.machinery.SourceFileLoader("cl_bytecode", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
sys.modules[loader.name] = cl
with patch.dict(os.environ, environment(Path(SEED.name) / "load-home"), clear=True):
    loader.exec_module(cl)


@contextlib.contextmanager
def fixture():
    with tempfile.TemporaryDirectory(prefix="case-", dir=SEED.name) as tmp:
        root = Path(tmp)
        clone = root / "validate"
        shutil.copytree(SEED_REPO, clone)
        home = root / "home"
        home.mkdir()
        with patch.dict(os.environ, environment(home), clear=True):
            yield SimpleNamespace(root=root, clone=clone)


def test_caches_go_at_checkout_kept_folders_stay_and_the_suite_writes_none():
    with fixture() as case:
        clone = case.clone
        commit = git(clone, "rev-parse", "HEAD")
        # Reproduce earlier-run caches, a stray .pyc and untracked file, plus kept build/input caches.
        for p in ("pkg/__pycache__/a.cpython-315.pyc", "__pycache__/top.pyc", "stray.pyc", "newfile",
                  "cargo-target/__pycache__/build.pyc", "weights/__pycache__/w.pyc", "weights/w.bin"):
            (clone / p).parent.mkdir(parents=True, exist_ok=True)
            (clone / p).write_text("x")
        (clone / ".git" / "land-check").write_text(cl.REMOTE_CHECK)
        seen = case.root / "seen.txt"
        suite = (f"python3 -c 'import pkg.a' && echo \"bytecode=$PYTHONDONTWRITEBYTECODE\" > {seen} && "
                 f"find . -path ./.git -prune -o \\( -name __pycache__ -o -name '*.pyc' \\) -print | sort >> {seen}")
        want = hashlib.sha1(b"").hexdigest()[:16]  # The fingerprint of true's empty output.
        env = dict(os.environ, LAND_KEEP="weights")
        env.pop("PYTHONDONTWRITEBYTECODE", None)
        result = subprocess.run(["sh", ".git/land-check", commit, suite, "true", want], cwd=clone,
                                capture_output=True, text=True, env=env, timeout=120)
        row = json.loads(result.stdout.strip().splitlines()[-1])
        assert row["result"] == "pass", (row, result.stderr)
        lines = seen.read_text().split()
        assert lines[0] == "bytecode=1", lines
        assert sorted(lines[1:]) == ["./cargo-target/__pycache__", "./cargo-target/__pycache__/build.pyc",
                                     "./weights/__pycache__", "./weights/__pycache__/w.pyc"], lines
        assert not (clone / "newfile").exists()
        assert (clone / "weights" / "w.bin").exists()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
