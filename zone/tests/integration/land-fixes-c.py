#!/opt/homebrew/bin/python3 -u
"""Actual zone-tool dispatch joins a shell child to session-environment isolation.

The seven other_team outcomes are covered by v2/tests/test_other_team.py.
"""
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
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests" / "integration"))
from quiet_seed import quiet_seed

ROOT = Path(__file__).resolve().parents[3]
SEED = tempfile.TemporaryDirectory(prefix="land-fixes-c-seed-", dir=ROOT)
SEED_ROOT = Path(SEED.name) / "seed"
SEED_REPO = SEED_ROOT / "repo"
(SEED_REPO / "tests").mkdir(parents=True)
(SEED_REPO / "tests" / "t.sh").write_text(
    '[ -z "$CODETEAM_MANIFEST" ] && [ -z "$CODETEAM_SESSION" ] && [ -z "$HERDR_SESSION" ] '
    '&& [ -n "$CODETEAM_HOME" ]\n'
)


def environment(home: Path) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
    env.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t",
               CODETEAM_QUEUE_DIR=str(home.parent / "build-queue"))
    return env


with patch.dict(os.environ, environment(Path(SEED.name) / "seed-home"), clear=True):
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=SEED_REPO, check=True, capture_output=True, text=True)
    quiet_seed(SEED_REPO)
    for args in (("add", "-A"), ("commit", "-qm", "init")):
        subprocess.run(["git", *args], cwd=SEED_REPO, check=True, capture_output=True, text=True)
    loader = importlib.machinery.SourceFileLoader("zt_fixes_c", str(ROOT / "bin" / "zone-tool"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    zt = importlib.util.module_from_spec(spec)
    sys.modules[loader.name] = zt
    loader.exec_module(zt)


@contextlib.contextmanager
def fixture():
    with tempfile.TemporaryDirectory(prefix="case-", dir=SEED.name) as folder:
        root = Path(folder)
        shutil.copytree(SEED_ROOT, root / "fixture")
        home = root / "home"
        home.mkdir()
        with patch.dict(os.environ, environment(home), clear=True):
            yield root / "fixture"


def test_zone_tool_dispatch_joins_real_shell_to_filtered_child_environment():
    with fixture() as root:
        env = dict(os.environ, CODETEAM_MANIFEST=str(root / "unused-team.toml"),
                   CODETEAM_SESSION="Orc-Fixture", HERDR_SESSION="fixture",
                   CODETEAM_HOME=str(ROOT))
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.chdir(root / "repo"), patch.dict(os.environ, env, clear=True), \
                contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = zt.COMMANDS["test-one"](["tests"])
        assert code == 0, stdout.getvalue() + stderr.getvalue()
        assert "ok   tests/t.sh" in stdout.getvalue(), stdout.getvalue()


def test_seed_copy_carries_no_background_maintenance_config():
    """The copied seed's own config sets maintenance.auto=false and gc.auto=0."""
    with fixture() as root:
        for key, expected in (("maintenance.auto", "false"), ("gc.auto", "0")):
            result = subprocess.run(
                ["git", f"--git-dir={root / 'repo' / '.git'}", "config", "--local", "--get", key],
                capture_output=True, text=True,
            )
            assert result.returncode == 0, f"{key}: {result.stderr}"
            assert result.stdout.strip() == expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
