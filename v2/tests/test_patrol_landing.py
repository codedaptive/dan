# codechi:test rit
"""Unit tests for finding work orders in a live land."""
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import pytest

from dan.model.errors import ProcessError
from dan.model.process import Result
from dan.patrol.patrol_landing import patrol_landing


def test_missing_land_wo_returns_empty_without_running_lands(patrol_inputs):
    t = SimpleNamespace(root=Path("/team"))
    ports = patrol_inputs()
    assert patrol_landing(ports, t, "/manifest.toml") == frozenset()
    assert not ports.proc.processes


def test_existing_land_wo_returns_landing_names(patrol_inputs):
    t = SimpleNamespace(root=Path("/team"))
    ports = patrol_inputs("/team/land/wo")
    ports.proc.programs["ps"] = lambda call: (0, Result(0, b"codeteam-land /manifest.toml land A --with B"))
    assert patrol_landing(ports, t, "/manifest.toml") == frozenset({"A", "B"})
    assert next(iter(ports.proc.processes.values())).invocation.argv == ("ps", "-axo", "command=")


def test_running_lands_error_returns_unknown(patrol_inputs):
    t = SimpleNamespace(root=Path("/team"))
    ports = patrol_inputs("/team/land/wo")
    ports.proc.programs.pop("ps", None)
    assert patrol_landing(ports, t, "/manifest.toml") is None


def test_directory_check_error_returns_unknown(patrol_inputs):
    t = SimpleNamespace(root=Path("/team"))
    ports = patrol_inputs()
    with mock.patch.object(ports.files, "info", side_effect=OSError("unavailable")):
        assert patrol_landing(ports, t, "/manifest.toml") is None


@pytest.mark.parametrize("failure", ["timeout", "missing", "nonzero"])
def test_patrol_landing_unknown_logs_once(patrol_inputs, failure):
    ports = patrol_inputs("/team/land/wo", now=1_800_000_000)
    ports.proc.programs.pop("ps", None)
    if failure != "missing":
        ports.proc.programs["ps"] = lambda inv: (11 if failure == "timeout" else 0, Result(1))
    logged, saved, meta = [], [], {}
    assert patrol_landing(ports, SimpleNamespace(root=Path("/team")), "/manifest.toml",
                          meta=meta, save=saved.append, log=logged.append) is None
    assert len(logged) == 1 and "landing list unknown" in logged[0]
    if failure == "timeout":
        assert ports.clock.now() == 1_800_000_010
        assert meta["ps_backoff_until"] == 1_800_003_610
        assert any(fields.get("ps_backoff_until") == 1_800_003_610 for fields in saved)


def test_patrol_landing_survivor_and_restart_single_flight(patrol_inputs):
    ports = patrol_inputs("/team/land/wo", now=1_800_000_000)
    t = SimpleNamespace(root=Path("/team"))
    meta, saved = {}, {}
    with mock.patch.object(ports.proc, "run", side_effect=ProcessError("child 4242 survived SIGKILL", timeout=10)):
        assert patrol_landing(ports, t, "/manifest.toml", meta=meta, save=saved.update) is None
    assert meta["ps_pid"] == 4242
    assert saved["ps_pid"] == 4242
    restarted = patrol_inputs("/team/land/wo", now=1_800_004_000)
    restarted.proc.programs["ps"] = lambda inv: (0, Result(0))
    restarted.proc.programs["survivor"] = lambda inv: (100, Result(0))
    pid = restarted.proc.spawn_detached(["survivor"])
    restarted.proc.processes[4242] = restarted.proc.processes.pop(pid)
    restarted.proc.processes[4242].started_us = int(saved["ps_pid_at"] * 1_000_000)
    logged = []
    assert patrol_landing(restarted, t, "/manifest.toml", meta=dict(saved), log=logged.append) is None
    assert len(logged) == 1 and "landing list unknown" in logged[0]
    assert all(p.invocation.argv[0] != "ps" for p in restarted.proc.processes.values())
    restarted.clock.sleep(101)
    assert patrol_landing(restarted, t, "/manifest.toml", meta=dict(saved)) == frozenset()
    assert any(p.invocation.argv[0] == "ps" for p in restarted.proc.processes.values())


def test_patrol_landing_timeout_backoff(patrol_inputs):
    ports = patrol_inputs("/team/land/wo", now=1_800_000_000)
    t = SimpleNamespace(root=Path("/team"))
    ports.proc.programs["ps"] = lambda inv: (11, Result(0))
    saved = {}
    assert patrol_landing(ports, t, "/manifest.toml", meta={}, save=saved.update) is None
    assert saved["ps_backoff_until"] == 1_800_003_610
    ports.proc.programs["ps"] = lambda inv: (0, Result(0))
    logged = []
    assert patrol_landing(ports, t, "/manifest.toml", meta=dict(saved), log=logged.append) is None
    assert len(logged) == 1 and "landing list unknown" in logged[0]
    assert len(ports.proc.processes) == 1
    ports.clock.sleep(3601)
    assert patrol_landing(ports, t, "/manifest.toml", meta=dict(saved)) == frozenset()
    assert len(ports.proc.processes) == 2
