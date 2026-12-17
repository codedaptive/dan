# codechi:test rit
"""Unit tests for finding work orders in a live land."""
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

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


def test_running_lands_error_returns_empty(patrol_inputs):
    t = SimpleNamespace(root=Path("/team"))
    assert patrol_landing(patrol_inputs("/team/land/wo"), t, "/manifest.toml") == frozenset()


def test_directory_check_error_returns_empty(patrol_inputs):
    t = SimpleNamespace(root=Path("/team"))
    ports = patrol_inputs()
    with mock.patch.object(ports.files, "info", side_effect=OSError("unavailable")):
        assert patrol_landing(ports, t, "/manifest.toml") == frozenset()
