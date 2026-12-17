# codechi:test zut
from unittest.mock import Mock

import pytest

from dan.runtime.doors.checks import walls_refusals


def test_share_module_verdicts_and_wall_arguments(runtime_session, tmp_path, monkeypatch):
    ports = runtime_session.ports
    walls = {"x/a": "owner", "x/b": "other"}
    reader = Mock(return_value=walls)
    ports.wall_reader = lambda: reader
    monkeypatch.setattr("dan.paths.walls.refused_by", lambda path, rules: rules.get(path))
    lanes = {"cli": {"path": "x", "owns": ["x/**", "bin/tool"]}}
    team, manifest = tmp_path / "team.json", tmp_path / "team.toml"
    assert walls_refusals(ports, team, lanes, "cli", ["x/b", "x/ok", "x/a"], manifest) == [
        ("x/b", "other"), ("x/a", "owner")
    ]
    reader.assert_called_once_with(lane="cli", zone="x", owns=lanes["cli"]["owns"],
                                   team_json=team, codeteam_home=ports.checkout, manifest=manifest)


def test_missing_rules_refuse_push(runtime_session):
    ports = runtime_session.ports
    ports.wall_reader = Mock(side_effect=ImportError("missing"))
    with pytest.raises(SystemExit, match="nothing was pushed"):
        walls_refusals(ports, None, {}, "cli", ["x"])
