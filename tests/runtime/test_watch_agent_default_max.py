"""Prove watch-agent's default wait limit and build_running's build detection.

default_max() (watch_agent/default_max.py under bin/land_v55/session, bound into bin/watch-agent) is the Bash
limit less a minute (at least 30 s), or 540 s when no limit is set (Bob's decision of 2026-11-05).
build_running() recognizes a worktree's xcodebuild process.
"""

import importlib.machinery
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture(scope="module")
def watch_agent():
    path = Path(__file__).resolve().parents[2] / "bin" / "watch-agent"
    loader = importlib.machinery.SourceFileLoader("watch_agent_default_max", str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    dont_write_bytecode = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = dont_write_bytecode
    return module


def test_default_max_is_one_minute_less_than_bash_limit(watch_agent, monkeypatch):
    monkeypatch.setenv("BASH_DEFAULT_TIMEOUT_MS", "1800000")
    assert watch_agent.default_max() == 1740


def test_default_max_without_bash_limit_is_540(watch_agent, monkeypatch):
    monkeypatch.delenv("BASH_DEFAULT_TIMEOUT_MS", raising=False)
    assert watch_agent.default_max() == 540


def test_default_max_has_a_30_second_floor(watch_agent, monkeypatch):
    monkeypatch.setenv("BASH_DEFAULT_TIMEOUT_MS", "60000")
    assert watch_agent.default_max() == 30


@pytest.mark.parametrize("ps_text,cwd,expected", [
    ("/usr/bin/xcodebuild build-for-testing -derivedDataPath /work/wo/runtime/agent-abc123/.build\n",
     "/work/wo/runtime/agent-abc123", True),
])
def test_build_running(watch_agent, monkeypatch, ps_text, cwd, expected):
    monkeypatch.setattr(watch_agent, "subprocess", SimpleNamespace(
        run=lambda *args, **kwargs: SimpleNamespace(stdout=ps_text)))
    assert watch_agent.build_running(cwd) == expected
