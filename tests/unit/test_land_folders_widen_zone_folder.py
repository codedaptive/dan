# codechi:test zit
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.folders import zones
from dan.model.errors import JjError
from dan.testing.landing_folders import folder_case
from dan.testing.landing_jobs import isolate


@pytest.mark.parametrize("case,calls,sleeps", [
    pytest.param("busy", 3, 2, id="busy-then-widens"),
    pytest.param("refused", 1, 0, id="other-error"),
])
def test_widen_zone_folder_wait(tmp_path, monkeypatch, capsys, case, calls, sleeps):
    error = JjError("folder busy" if case == "busy" else "folder refused")
    error.answer = {"outcome": case, "exit": 4 if case == "busy" else 3,
                    "lines": ["the lock /repo/.git/wuji/locks/folders.lock is held by pid 4242" if case == "busy"
                              else "ref moved"]}
    widen = Mock(side_effect=[error, error, None] if case == "busy" else [error])
    ports = folder_case(tmp_path, try_exclusive=nullcontext)
    ports.history.zit_lock = lambda *args, **kwargs: nullcontext()
    ports.history.widen_folder = widen
    sleep = Mock(wraps=ports.clock.sleep)
    monkeypatch.setattr(ports.clock, "sleep", sleep)

    zones.widen_zone_folder(ports, SimpleNamespace(repo=tmp_path, dir=tmp_path), "web", tmp_path / "web",
                         paths=["a"], wait=True)

    assert widen.call_count == calls and sleep.call_count == sleeps
    stderr = capsys.readouterr().err
    if case == "busy":
        lines = stderr.splitlines()
        assert len(lines) == 1 and "zone folder web" in lines[0] and "pid 4242" in lines[0]
        assert "not widened" not in stderr
    else:
        assert stderr == "zone folder web not widened: folder refused\n"


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, zones, 'git')
