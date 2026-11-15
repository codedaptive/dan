import importlib.machinery
import importlib.util
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def codeteam():
    environment = os.environ.copy()
    dont_write_bytecode = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        if "herdr" in os.environ.get("SSH_AUTH_SOCK", ""):
            os.environ.pop("SSH_AUTH_SOCK")
        for name in ("CT_COMPACT_HOURS", "CT_EXIT_HOURS", "CT_SWAP_IDLE_MIN", "CT_API_RESUME_PER_RUN"):
            os.environ.pop(name, None)
        loader = importlib.machinery.SourceFileLoader("codeteam", str(ROOT / "bin" / "codeteam"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        return module
    finally:
        sys.dont_write_bytecode = dont_write_bytecode
        os.environ.clear()
        os.environ.update(environment)


@pytest.fixture
def calls(codeteam, monkeypatch):
    recorded = SimpleNamespace(events=[], osa=[], appear_after_osa=False)

    def tmux(*args):
        recorded.events.append(("tmux", *args))
        missing = args[0] in ("has-session", "list-sessions")
        if args[0] == "has-session" and recorded.appear_after_osa and recorded.osa:
            missing = False
        return SimpleNamespace(returncode=int(missing), stdout="", stderr="")

    def osa(script):
        recorded.osa.append(script)
        return True

    monkeypatch.setattr(codeteam, "tmux", tmux)
    monkeypatch.setattr(codeteam, "osa", osa)
    monkeypatch.setattr(codeteam, "tmux_setup", lambda: recorded.events.append(("setup",)))
    monkeypatch.setattr(codeteam.time, "sleep", lambda _: None)
    monkeypatch.setattr(codeteam.sys, "platform", "darwin")
    return recorded


def test_tmux_add_no_terminal_starts_detached_session(codeteam, calls, monkeypatch):
    monkeypatch.setenv("CODETEAM_NO_TERMINAL", "1")
    exited = False
    try:
        codeteam.tmux_add("team", "worker", "/tmp/launch.sh")
    except SystemExit:
        exited = True

    assert calls.osa == []
    assert calls.events == [
        ("tmux", "has-session", "-t", "=team"),
        ("tmux", "list-sessions"),
        ("tmux", "new-session", "-d", "-s", "team", "-n", "worker", "-x", "220", "-y", "60", "/bin/bash -l '/tmp/launch.sh'"),
        ("setup",),
        ("tmux", "set-option", "-w", "-t", "=team:worker", "automatic-rename", "off"),
        ("tmux", "set-option", "-w", "-t", "=team:worker", "allow-rename", "off"),
    ]
    assert not exited


def test_tmux_add_without_override_uses_terminal(codeteam, calls, monkeypatch):
    monkeypatch.delenv("CODETEAM_NO_TERMINAL", raising=False)
    calls.appear_after_osa = True

    codeteam.tmux_add("team", "worker", "/tmp/launch.sh")

    assert len(calls.osa) == 1
    assert "do script" in calls.osa[0]
    assert "new-session" in calls.osa[0]
