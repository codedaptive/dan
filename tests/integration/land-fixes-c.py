#!/opt/homebrew/bin/python3 -u
"""Actual zone-tool dispatch joins a shell child to session-environment isolation.

The seven other_team assertions remain pending v2's unit destination coverage.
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
from types import SimpleNamespace
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
SEED = tempfile.TemporaryDirectory(prefix="land-fixes-c-seed-", dir=ROOT)
SEED_ROOT = Path(SEED.name) / "seed"
SEED_REPO = SEED_ROOT / "repo"
(SEED_REPO / "tests").mkdir(parents=True)
(SEED_REPO / "tests" / "t.sh").write_text(
    '[ -z "$CODETEAM_MANIFEST" ] && [ -z "$CODETEAM_SESSION" ] && [ -z "$HERDR_SESSION" ] '
    '&& [ -n "$CODETEAM_HOME" ]\n'
)
for name in ("tessera", "codeteam", "moot"):
    (SEED_ROOT / f"{name}.toml").write_text(f'product = "{name}"\n')


def environment(home: Path) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
    env.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t",
               CODETEAM_QUEUE_DIR=str(home.parent / "build-queue"))
    return env


with patch.dict(os.environ, environment(Path(SEED.name) / "seed-home"), clear=True):
    for args in (("init", "-q", "-b", "main"), ("add", "-A"), ("commit", "-qm", "init")):
        subprocess.run(["git", *args], cwd=SEED_REPO, check=True, capture_output=True, text=True)
    loader = importlib.machinery.SourceFileLoader("zt_fixes_c", str(ROOT / "bin" / "zone-tool"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    zt = importlib.util.module_from_spec(spec)
    sys.modules[loader.name] = zt
    loader.exec_module(zt)
    sys.path.insert(0, str(ROOT / "v2"))
    from codeteam2 import cli


@contextlib.contextmanager
def fixture():
    with tempfile.TemporaryDirectory(prefix="case-", dir=SEED.name) as folder:
        root = Path(folder)
        shutil.copytree(SEED_ROOT, root / "fixture")
        home = root / "home"
        home.mkdir()
        with patch.dict(os.environ, environment(home), clear=True):
            yield root / "fixture"


@pytest.mark.parametrize("product,recipient,kind,destination", [
    ("tessera", "codeteam", "REQUEST", "codeteam"),
    ("tessera", "Orc-Codeteam", "NOTE", "codeteam"),
    ("tessera", "codeteam", "ANSWER", None),
    ("tessera", "Orc-Moot", "ANSWER", "moot"),
    ("tessera", "Orc-Tessera", "NOTE", None),
    ("tessera", "Orc-Nobody", "NOTE", None),
    ("codeteam", "Orc-Tessera", "ANSWER", "tessera"),
])
def test_other_team_routing_pending_v2_unit_coverage(product, recipient, kind, destination):
    with fixture() as root:
        team = SimpleNamespace(product=product, manifest=str(root / f"{product}.toml"))
        actual = cli.other_team(team, recipient, kind)
        if destination is None:
            assert actual is None
        else:
            assert actual == root / f"{destination}.toml"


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


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
