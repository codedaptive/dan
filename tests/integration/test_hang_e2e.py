"""Integration (D281): spec v5.2's hang rule end to end (D314). `zone-tool test` runs a real child in a scratch git
repo with a short hang window: a silent, idle child is stopped and recorded HUNG (exit 124, `zone-test: HUNG:` on
stderr); a child that keeps printing while idle runs past the window and passes. That the process under a hung run is
gone afterwards takes launchd reaping the orphan, a live OS service, so it is validation:
tests/validation/hang-orphan-reaped.py (rule 11, S-33; codeteam-jj #4671).
Joins: bin/zone-tool's cmd_test, share/codeteam_hang.py (tree CPU from proc_pid_rusage, the window), kill_tree, the
record file and real processes. Skipped unless CODETEAM_TEST_GROUP=integration."""
import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

import pytest

pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
                                reason="integration group only (D281); run with CODETEAM_TEST_GROUP=integration")

HOME = Path(__file__).resolve().parents[2]
ZONE_TOOL = str(HOME / "bin" / "zone-tool")
WINDOW = 2  # seconds: CODETEAM_HANG_WINDOW for these runs; the printing child outlives it twice over


def environment(home: Path) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
    # Copies of the seed must not race detached Git maintenance or its transient lock files.
    env.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_CONFIG_COUNT="2", GIT_CONFIG_KEY_0="gc.auto", GIT_CONFIG_VALUE_0="0",
               GIT_CONFIG_KEY_1="maintenance.auto", GIT_CONFIG_VALUE_1="false",
               GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t",
               CODETEAM_HANG_WINDOW=str(WINDOW), CODETEAM_HANG_CPU_PCT="1")
    return env


@pytest.fixture(scope="module")
def seed():
    with tempfile.TemporaryDirectory(prefix="hang-e2e-seed-", dir=HOME) as folder:
        root = Path(folder)
        repo = root / "repo"
        repo.mkdir()
        with patch.dict(os.environ, environment(root / "seed-home"), clear=True):
            for args in (("init", "-q", "-b", "main"),
                         ("commit", "-q", "--allow-empty", "-m", "start")):
                subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)
            loader = importlib.machinery.SourceFileLoader("zt_hang_e2e", ZONE_TOOL)
            spec = importlib.util.spec_from_loader(loader.name, loader)
            module = importlib.util.module_from_spec(spec)
            sys.modules[loader.name] = module
            loader.exec_module(module)
        yield root, module


@pytest.fixture
def repo(seed):
    root, module = seed
    with tempfile.TemporaryDirectory(prefix="case-", dir=root) as folder:
        case = Path(folder)
        tree = case / "repo"
        shutil.copytree(root / "repo", tree)
        home = case / "home"
        home.mkdir()
        with patch.dict(os.environ, environment(home), clear=True):
            yield tree, module


def zone_test(repo, *cmd):
    tree, module = repo
    stdout, stderr = io.StringIO(), io.StringIO()
    # Only dispatch is in-process: cmd_test still launches and watches the actual
    # child, samples actual tree CPU, kills actual descendants and writes records.
    with contextlib.chdir(tree), contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        code = module.cmd_test(["--key", "hang-e2e", "--", *cmd])
    return subprocess.CompletedProcess(cmd, code, stdout.getvalue(), stderr.getvalue())


def record(repo):
    tree, _ = repo
    (path,) = tree.glob(".test-record-*.json")
    return json.loads(path.read_text())


def test_a_silent_idle_child_is_hung_and_recorded(repo):
    r = zone_test(repo, "/bin/sh", "-c", "sleep 300 & wait")
    assert r.returncode == 124, (r.returncode, r.stdout, r.stderr)
    assert "zone-test: HUNG:" in r.stderr
    rec = record(repo)
    assert (rec["result"], rec["exit"]) == ("HUNG", 124)
    assert rec["reason"].startswith("hung:")


def test_a_child_that_keeps_printing_runs_past_the_window_and_passes(repo):
    script = "i=0; while [ $i -lt 10 ]; do echo tick $i; sleep 0.5; i=$((i+1)); done"
    r = zone_test(repo, "/bin/sh", "-c", script)
    assert r.returncode == 0, (r.returncode, r.stdout, r.stderr)
    assert "HUNG" not in r.stderr
    assert "tick 9" in r.stdout
    rec = record(repo)
    assert (rec["result"], rec["exit"], rec["reason"]) == ("PASS", 0, None)
