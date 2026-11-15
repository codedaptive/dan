"""G7 reach and integration command contracts."""
import importlib.machinery
import importlib.util
import subprocess
import sys

import pytest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

loader = importlib.machinery.SourceFileLoader("cl_g7_commands", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def test_empty_paths_skip_reach_and_steps(monkeypatch, tmp_path, capsys):
    reach, steps = Mock(), Mock()
    monkeypatch.setattr(cl, "reach", reach)
    monkeypatch.setattr(cl, "zone_steps", steps)
    assert cl.g7_commands(object(), tmp_path, "base", []) == []
    assert capsys.readouterr().out == "G7: no integration tests reach this landing\n"
    reach.assert_not_called()
    steps.assert_not_called()


def test_only_reached_root_command_is_prefixed_and_printed(monkeypatch, tmp_path, capsys):
    team = object()
    reach = Mock(return_value=["app"])
    steps = Mock(return_value=[("tests app (app)", "make --no-print-directory zone-test-one DIR=app CLASS=land")])
    monkeypatch.setattr(cl, "reach", reach)
    monkeypatch.setattr(cl, "zone_steps", steps)
    result = cl.g7_commands(team, tmp_path, "base", ["app/a.py"])
    assert result == [{"step": "tests app (app)", "command": "GROUP=integration CODETEAM_TEST_GROUP=integration make --no-print-directory zone-test-one DIR=app CLASS=land"}]
    assert capsys.readouterr().out == (f"G7: run these commands in {tmp_path}, and only these:\n"
                                      "  GROUP=integration CODETEAM_TEST_GROUP=integration make --no-print-directory zone-test-one DIR=app CLASS=land\n")
    reach.assert_called_once_with(team, tmp_path, ["app/a.py"], base="base")
    steps.assert_called_once_with(team, tmp_path, ["app"], ["app/a.py"], in_scope=cl.in_scope,
                                  zone_tests=cl.zone_tests, test_folders=cl.test_folders, rit_roots=cl.rit_roots,
                                  lane_rec=cl.lane_rec, lane_test_key=cl.lane_test_key,
                                  repo_integration_steps=cl.repo_integration_steps,
                                  zone_tool=str(cl.HERE / "zone-tool"), test_template=cl.TEST_TEMPLATE)


def test_changed_test_file_reaches_as_itself_and_no_steps_prints_none(monkeypatch, tmp_path, capsys):
    team = object()
    reach = Mock(return_value=["app"])
    monkeypatch.setattr(cl, "reach", reach)
    monkeypatch.setattr(cl, "zone_steps", Mock(return_value=[]))
    assert cl.g7_commands(team, tmp_path, "base", ["app/tests/test_a.py"]) == []
    reach.assert_called_once_with(team, tmp_path, ["app/tests/test_a.py"], base="base")
    assert capsys.readouterr().out == "G7: no integration tests reach this landing\n"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
