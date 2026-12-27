import io
import json
import os
import signal
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

import codeteam2.program as program
import dan.program.team_memory as team_memory_program
from dan.fakes.clock import FakeClock
from dan.model.errors import NetworkError
from dan.fakes.panes import FakePanes
from dan.model.team import Session
from dan.scheduler.runtime import Runtime
from test_team_hc_support import hc_team  # noqa: F401


def _runtime(herdr=None):
    herdr = herdr or FakePanes(FakeClock())
    team = SimpleNamespace(
        product="dan-2x",
        data=SimpleNamespace(
            assistants={
                "Director-Dan2x": {"agent": "director"},
                "Designer-Dan2x": {"role": "designer"},
                "Nagatha": {"agent": "integration-builder"},
                "Kong": {"agent": "spec-guard", "role": "guard"},
            },
            manifest={"seats": {"lander": "Nagatha"}},
            root=Path("/team"),
        ),
        team_json=lambda: {},
        ports=SimpleNamespace(
            seats=SimpleNamespace(
                launch_target=lambda team_json, key: SimpleNamespace(
                    display={"orc": "Orc-Dan2x"}.get(key, key)
                )
            )
        ),
    )
    rt = Runtime.__new__(Runtime)
    rt.team = team
    rt.herdr = herdr
    return rt, herdr


def _session(key, kind, agent):
    return Session(key, key, kind, agent, Path("/team"))


def _tab_label(herdr, workspace, pane):
    pane_tab = next(row["tab_id"] for row in herdr.panes(workspace) if row["pane_id"] == pane)
    return next(row["label"] for row in herdr.tabs(workspace) if row["tab_id"] == pane_tab)


def _bounded(name, call, seconds=10):
    def timeout(signum, frame):
        pytest.fail(f"wait '{name}' passed its {seconds} s bound")

    previous = signal.signal(signal.SIGALRM, timeout)
    try:
        signal.setitimer(signal.ITIMER_REAL, seconds)
        return call()
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def _prompt(root, number):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        for path in root.glob(f"**/*-prompt-{number}"):
            if path.is_file():
                return path.read_bytes()
        time.sleep(0.05)
    pytest.fail(f"wait 'prompt-{number}' passed its 10 s bound")


@pytest.fixture
def tab_runtime():
    return _runtime


@pytest.fixture
def tab_session():
    return _session


@pytest.fixture
def tab_label():
    return _tab_label


@pytest.fixture
def bounded():
    return _bounded


@pytest.fixture
def stand_in_prompt():
    return _prompt


@pytest.fixture
def memory_program(tmp_path, monkeypatch):
    home, repo = tmp_path / "home", tmp_path / "repo"
    home.mkdir()
    repo.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("CODETEAM_CLAUDE_JSON", str(tmp_path / "claude.json"))
    monkeypatch.setenv("CODETEAM_SESSION", "orc")
    monkeypatch.setenv("PATH", os.environ.get("PATH", ""))
    monkeypatch.setenv("GIT_SSH_COMMAND", os.environ.get("GIT_SSH_COMMAND", ""))
    monkeypatch.setattr(program, "open_runtime", lambda *args, **kwargs: SimpleNamespace())
    monkeypatch.setattr(sys, "stdin", io.StringIO("handoff body\n"))
    catalog = tmp_path / "catalog"
    policy = catalog / "products" / "e2eteam" / "memory-access.toml"
    policy.parent.mkdir(parents=True)
    policy.write_text('[memory-access.repo-orchestrator]\nrepo = "read-write"\ncentral = "read-write"\nhandoff = "team"\n')
    machine = home / ".codeteam" / "machine.toml"
    machine.parent.mkdir()
    machine.write_text(f'[memory.policy]\ncatalog = {json.dumps(str(catalog))}\n')
    program.loop_session.cache_clear()
    try:
        manifest = tmp_path / "team.toml"
        manifest.write_text(
            f'product = "e2eteam"\nrepo = {json.dumps(str(repo))}\n'
            f'worktree_root = {json.dumps(str(tmp_path / "team"))}\n'
            'repo_name = "e2eteam"\nbase = "main"\norc_agent = "repo-orchestrator"\n'
            '[memory]\nrepo_url = "http://127.0.0.1:1/mcp"\n'
        )
        team = program.open_team(manifest)
        team.ports.seats.session.team_file.write_text('{"lanes": {}}')
        yield SimpleNamespace(home=home, manifest=manifest, backend=team.home / "ledger/memory-backend")
    finally:
        program.loop_session.cache_clear()


@pytest.fixture
def memory_net(monkeypatch):
    posts = []

    class OfflineNet:
        def post(self, *args, **kwargs):
            posts.append((args, kwargs))
            raise NetworkError("network disabled")

    monkeypatch.setattr(team_memory_program, "HttpNet", OfflineNet)
    return posts
