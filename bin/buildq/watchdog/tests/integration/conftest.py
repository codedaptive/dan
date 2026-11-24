"""Scratch watchdog worlds and real subprocess recording, with a fake external tmutil."""

import os
from pathlib import Path
import runpy
import subprocess
import time

import pytest


_CALLS = []


@pytest.fixture
def watchdog(monkeypatch, commands):
    """Return (wd, module): the watchdog loaded by the unit conftest and its module(name) lookup.

    Import check before the loader's guard, so disk_emergency, snapshot_dates and the shared sweeps bind the first
    test's real-call recording wrappers as subprocess defaults. Their wrappers share _CALLS, cleared for each test.
    """
    setup = runpy.run_path(str(Path(__file__).parents[1] / "conftest.py"))
    monkeypatch.syspath_prepend(str(Path(__file__).parents[5] / "share"))
    monkeypatch.syspath_prepend(str(Path(__file__).parents[4]))
    # Bind subprocess defaults before the loader's import-time guard replaces them.
    setup["module"]("check")
    wd, _ = setup["load_watchdog"]()
    return wd, setup["module"]


@pytest.fixture
def commands(monkeypatch):
    """Return the shared argv list for real subprocess.run and Popen calls, including bound defaults."""
    calls = _CALLS
    calls.clear()
    real_run, real_popen = subprocess.run, subprocess.Popen

    def run(argv, *args, **kwargs):
        calls.append(argv)
        return real_run(argv, *args, **kwargs)

    def popen(argv, *args, **kwargs):
        calls.append(argv)
        return real_popen(argv, *args, **kwargs)

    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(subprocess, "Popen", popen)
    return calls


@pytest.fixture
def tmutil(tmp_path, monkeypatch):
    """Return the initially absent file where fake PATH tmutil appends its arguments, one line per call.

    The fake prints no snapshot dates.
    """
    tools = tmp_path / "tools"
    tools.mkdir()
    record = tmp_path / "tmutil-calls"
    tool = tools / "tmutil"
    tool.write_text(f"#!/bin/sh\nprintf '%s\\n' \"$*\" >> '{record}'\n")
    tool.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tools}:/usr/bin:/bin")
    return record


@pytest.fixture
def disk_world(tmp_path, monkeypatch, watchdog, tmutil):
    """Return (tree, state): team-t/wo/A/one with target and cargo-target aged two hours, and the state path.

    Point manifests.TEAMS/DEVLOP, check_teams.STATE, old_generations.COMPILE_CACHE, disk_emergency.COMPILE_CACHE,
    trim_sccache.SCCACHE_DIR, sccache_cap.SCCACHE_CONFIG, runs_from.LAUNCH_AGENTS and the queue into tmp_path.
    """
    _, module = watchdog
    teams, queue, agents = (tmp_path / name for name in ("teams", "queue", "agents"))
    for path in (teams, queue, agents):
        path.mkdir()
    root = tmp_path / "team-t"
    tree = root / "wo" / "A" / "one"
    for name in ("target", "cargo-target"):
        (tree / name).mkdir(parents=True)
        (tree / name / "output").write_text("build")
    (tree / ".git").write_text("gitdir: x\n")
    (teams / "t.toml").write_text(f'worktree_root = "{root}"\n[env]\nCODETEAM_CARGO_TARGET = "1"\n')
    old = time.time() - 7200
    for path in [tree, *tree.rglob("*")]:
        os.utime(path, (old, old))
    state = tmp_path / "state.json"
    for name, attr, value in (
        ("manifests", "TEAMS", teams), ("manifests", "DEVLOP", tmp_path),
        ("check_teams", "STATE", state), ("old_generations", "COMPILE_CACHE", tmp_path / "cache"),
        ("disk_emergency", "COMPILE_CACHE", tmp_path / "cache"),
        ("trim_sccache", "SCCACHE_DIR", tmp_path / "sccache"),
        ("sccache_cap", "SCCACHE_CONFIG", tmp_path / "missing-config"),
        ("runs_from", "LAUNCH_AGENTS", agents),
    ):
        monkeypatch.setattr(module(name), attr, value)
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(queue))
    monkeypatch.delenv("CODETEAM_DISK_MIN_GB", raising=False)
    return tree, state
