import signal
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.panes import FakePanes
from dan.model.team import Session
from dan.scheduler.runtime import Runtime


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
        for pattern in (f"**/stand-in/prompt-{number}", f"**/*-prompt-{number}"):
            for path in root.glob(pattern):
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
