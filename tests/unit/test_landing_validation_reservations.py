#!/opt/homebrew/bin/python3 -u
# codechi:test zit
"""Stage 6's reservation decisions with a fake store and a fixed UTC clock (D510, Orc-Aimodel #4461)."""
import contextlib
import io
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from dan.landing.validation import runner
from dan.testing.landing_jobs import isolate
from dan.testing.validation import validation_inputs

REMOTE = {"host": "alphaLLM", "path": "~/devlop/landing/x", "suite": "make test"}
LOCAL = {"host": "local", "local": True, "path": "/tmp/v", "suite": "make test"}
C = "c0ffee1234567890"
NOW = 1794744000.0                      # 2026-11-15 12:00:00 UTC
HERE = Path("/x/codeteam/bin")
HELD = {"host": "alphaLLM", "by": "aimodel", "reason": "S-208 timed run", "since": NOW, "until": NOW + 1800}


class FakeStore:
    """Stands in for the HostReservation class: calling it gives itself, and each method call is recorded."""

    def __init__(self, held=None):
        self.row = held
        self.calls = []

    def __call__(self, run_dir):
        self.calls.append(("open", run_dir))
        return self

    def held(self, host, now):
        self.calls.append(("held", host, now))
        return self.row

def team(stem="moot"):
    return SimpleNamespace(m={}, manifest=Path(f"/x/teams/{stem}.toml"), c=lambda key, default=None: default, v55=False)


def due(tier, store, said, commit=C):
    ports = validation_inputs(reservations=store, localtime=time.gmtime, halted=lambda _: False,
                              runner_unmoved=lambda *_: False, move_tip=lambda _: None,
                              stage_rows=lambda *_: [], unchanged_since_pass=lambda *_: None)
    ports.root = HERE.parent
    ports.reservation_said = said
    ports.clock.sleep(NOW)
    with patch.object(runner, "stage6_target", return_value=commit), \
            patch.object(runner, "alpha_cfg", return_value=tier), patch.object(runner, "validation_rows", return_value=[]), \
            patch.object(runner, "validate_due", return_value=True), contextlib.redirect_stdout(io.StringIO()) as out:
        return runner.due_validation(ports, team()), out.getvalue()


def test_unreserved_host_is_due():
    store = FakeStore()
    assert due(REMOTE, store, set()) == ((REMOTE, C), "")
    assert store.calls == [("open", Path("/x/codeteam/run")), ("held", "alphaLLM", NOW)]


def test_reserved_host_starts_no_run_and_says_why_once_per_commit():
    store, said = FakeStore(held=HELD), set()
    line = "Stage 6 at c0ffee1234 waits: alphaLLM is reserved by aimodel until 12:30 (S-208 timed run)\n"
    assert due(REMOTE, store, said) == (None, line)
    assert due(REMOTE, store, said) == (None, "")
    assert due(REMOTE, store, said, commit="beef5678901234") == (
        None, "Stage 6 at beef567890 waits: alphaLLM is reserved by aimodel until 12:30 (S-208 timed run)\n")


def test_local_tier_never_asks_about_a_reservation():
    store = FakeStore(held=HELD)
    assert due(LOCAL, store, set()) == ((LOCAL, C), "")
    assert store.calls == []


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, runner, 'halted', 'move_tip', 'runner_unmoved', 'unchanged_since_pass')
