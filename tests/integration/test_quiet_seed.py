"""Shared seed setup joins real Git config and copied repository files."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from unittest.mock import patch

import pytest

from quiet_seed import quiet_seed


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)
ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("bare", [False, True])
def test_copied_seed_is_quiet_without_changing_inherited_git_dir(bare: bool) -> None:
    with tempfile.TemporaryDirectory(prefix="quiet-seed-", dir=ROOT) as folder:
        root = Path(folder)
        env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        with patch.dict(os.environ, env, clear=True):
            outer = root / "outer.git"
            subprocess.run(["git", "init", "--bare", "-q", str(outer)], check=True)
            original = (outer / "config").read_bytes()
            seed = root / "seed"
            subprocess.run(["git", "init", "-q", *(["--bare"] if bare else []), str(seed)], check=True)
            with patch.dict(os.environ, GIT_DIR=str(outer)):
                quiet_seed(seed, bare=bare)
            assert (outer / "config").read_bytes() == original
            copied = root / "copy"
            shutil.copytree(seed, copied)
            git_dir = copied if bare else copied / ".git"
            result = subprocess.run(
                ["git", f"--git-dir={git_dir}", "config", "--local", "--get-regexp", "^(maintenance.auto|gc.auto)$"],
                check=True, capture_output=True, text=True,
            )
            assert result.stdout.splitlines() == ["maintenance.auto false", "gc.auto 0"]
