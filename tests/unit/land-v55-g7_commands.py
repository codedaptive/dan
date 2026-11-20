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


@pytest.fixture(autouse=True)
def no_checks(monkeypatch):
    monkeypatch.setattr(cl, "check_slot_steps", Mock(return_value=None), raising=False)


def team_with_check(value=None):
    return SimpleNamespace(c=lambda key, default=None: value if key == "check" else default)


def test_empty_paths_skip_reach_and_steps(monkeypatch, tmp_path, capsys):
    reach, steps = Mock(), Mock()
    monkeypatch.setattr(cl, "reach", reach)
    monkeypatch.setattr(cl, "zone_steps", steps)
    assert cl.g7_commands(object(), tmp_path, "base", []) == []
    assert capsys.readouterr().out == "G7: no integration tests reach this landing\n"
    reach.assert_not_called()
    steps.assert_not_called()
    cl.check_slot_steps.assert_not_called()


def test_only_reached_root_command_is_prefixed_and_printed(monkeypatch, tmp_path, capsys):
    team = team_with_check()
    reach = Mock(return_value=["app"])
    steps = Mock(return_value=[("tests app (app)", "make --no-print-directory zone-test-one DIR=app CLASS=land")])
    monkeypatch.setattr(cl, "reach", reach)
    monkeypatch.setattr(cl, "zone_steps", steps)
    result = cl.g7_commands(team, tmp_path, "base", ["app/a.py"])
    assert result == [{"step": "tests app (app)", "command": "( export GROUP=integration CODETEAM_TEST_GROUP=integration; make --no-print-directory zone-test-one DIR=app CLASS=land\n)"}]
    assert capsys.readouterr().out == (f"G7: run these commands in {tmp_path}, and only these:\n"
                                      "--- G7 step 1 of 1: tests app (app) ---\n"
                                      "( export GROUP=integration CODETEAM_TEST_GROUP=integration; make --no-print-directory zone-test-one DIR=app CLASS=land\n)\n"
                                      "--- end of G7 step 1 ---\n")
    reach.assert_called_once_with(team, tmp_path, ["app/a.py"], base="base")
    steps.assert_called_once_with(team, tmp_path, ["app"], ["app/a.py"], in_scope=cl.in_scope,
                                  zone_tests=cl.zone_tests, test_folders=cl.test_folders, rit_roots=cl.rit_roots,
                                  lane_rec=cl.lane_rec, lane_test_key=cl.lane_test_key,
                                  repo_integration_steps=cl.repo_integration_steps,
                                  zone_tool=str(cl.HERE / "zone-tool"), test_template=cl.TEST_TEMPLATE)


def test_multiline_command_is_printed_verbatim_between_markers(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cl, "reach", Mock(return_value=["app"]))
    monkeypatch.setattr(cl, "zone_steps", Mock(return_value=[("test app", "make test # why")]))
    cl.g7_commands(team_with_check(), tmp_path, "base", ["app/a.py"])
    assert capsys.readouterr().out == (
        f"G7: run these commands in {tmp_path}, and only these:\n"
        "--- G7 step 1 of 1: test app ---\n"
        "( export GROUP=integration CODETEAM_TEST_GROUP=integration; make test # why\n)\n"
        "--- end of G7 step 1 ---\n"
    )


def test_changed_test_file_reaches_as_itself_and_no_steps_prints_none(monkeypatch, tmp_path, capsys):
    team = team_with_check()
    reach = Mock(return_value=["app"])
    monkeypatch.setattr(cl, "reach", reach)
    monkeypatch.setattr(cl, "zone_steps", Mock(return_value=[]))
    assert cl.g7_commands(team, tmp_path, "base", ["app/tests/test_a.py"]) == []
    reach.assert_called_once_with(team, tmp_path, ["app/tests/test_a.py"], base="base")
    assert capsys.readouterr().out == "G7: no integration tests reach this landing\n"


def test_check_before_tests_and_guidance(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cl, "reach", Mock(return_value=["app"]))
    monkeypatch.setattr(cl, "check_slot_steps", Mock(return_value=[("check app", "check-command")]))
    monkeypatch.setattr(cl, "zone_steps", Mock(return_value=[("test app", "test-command")]))
    assert cl.g7_commands(team_with_check(), tmp_path, "base", ["app/a.py"]) == [
        {"step": "check app", "command": "( export GROUP=integration CODETEAM_TEST_GROUP=integration; check-command\n)"},
        {"step": "test app", "command": "( export GROUP=integration CODETEAM_TEST_GROUP=integration; test-command\n)"},
    ]
    assert capsys.readouterr().out == (
        f"G7: run these commands in {tmp_path}, and only these:\n"
        "--- G7 step 1 of 2: check app ---\n"
        "( export GROUP=integration CODETEAM_TEST_GROUP=integration; check-command\n)\n"
        "--- end of G7 step 1 ---\n"
        "--- G7 step 2 of 2: test app ---\n"
        "( export GROUP=integration CODETEAM_TEST_GROUP=integration; test-command\n)\n"
        "--- end of G7 step 2 ---\n"
        "G7: a failing check step prints each finding as <path>:<line> ...; give each such line to land-verdict fail as a --failure; "
        "a check step that prints \"the check could not run:\" names no code: hold the verdict and tell the orchestrator\n"
    )


def test_check_only_is_returned(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cl, "reach", Mock(return_value=["app"]))
    monkeypatch.setattr(cl, "check_slot_steps", Mock(return_value=[("check app", "check-command")]))
    monkeypatch.setattr(cl, "zone_steps", Mock(return_value=[]))
    assert cl.g7_commands(team_with_check(), tmp_path, "base", ["app/a.py"]) == [
        {"step": "check app", "command": "( export GROUP=integration CODETEAM_TEST_GROUP=integration; check-command\n)"}]
    assert "no integration tests reach" not in capsys.readouterr().out


def test_empty_land_check_disables_check_slot(monkeypatch, tmp_path):
    monkeypatch.setattr(cl, "reach", Mock(return_value=["app"]))
    monkeypatch.setattr(cl, "zone_steps", Mock(return_value=[]))
    assert cl.g7_commands(team_with_check(""), tmp_path, "base", ["app/a.py"]) == []
    cl.check_slot_steps.assert_not_called()


def test_code_read_roles_union_original_and_code_view_reach(monkeypatch, tmp_path):
    team = SimpleNamespace(c=lambda key, default=None: "rit_" if key == "rit_selector" else default,
                           marker="team attribute")
    reach = Mock(side_effect=[["zone", "cli"], ["app", "cli"]])
    steps = Mock(return_value=[])
    monkeypatch.setattr(cl, "reach", reach)
    monkeypatch.setattr(cl, "zone_steps", steps)
    cl.g7_commands(team, tmp_path, "base", ["roles/zone-v55.md"])
    assert reach.call_count == 2
    assert reach.call_args_list[0].args == (team, tmp_path, ["roles/zone-v55.md"])
    assert reach.call_args_list[0].kwargs == {"base": "base"}
    step_team, folder, zones, paths = steps.call_args.args
    assert reach.call_args_list[1].args == (step_team, tmp_path, ["roles/zone-v55.md"])
    assert reach.call_args_list[1].kwargs == {"base": "base"}
    assert step_team is not team
    assert step_team.c("docs_only_suffixes", [".md"]) == []
    assert step_team.c("rit_selector", None) == "rit_"
    assert step_team.marker == "team attribute"
    assert folder == tmp_path
    assert zones == ["app", "cli", "zone"]
    assert paths == ["roles/zone-v55.md"]
    cl.check_slot_steps.assert_called_once_with(team, tmp_path, ["app", "cli", "zone"])


def test_code_read_roles_remove_plain_documents_from_zone_steps(monkeypatch, tmp_path):
    team = team_with_check()
    reach = Mock(side_effect=[["cli"], ["cli"]])
    steps = Mock(return_value=[])
    monkeypatch.setattr(cl, "reach", reach)
    monkeypatch.setattr(cl, "zone_steps", steps)
    paths = ["roles/zone-v55.md", "docs/design/SPEC.md", "bin/x.py"]
    cl.g7_commands(team, tmp_path, "base", paths)
    assert reach.call_count == 2
    assert reach.call_args_list[0].args == (team, tmp_path, paths)
    assert reach.call_args_list[0].kwargs == {"base": "base"}
    step_team = steps.call_args.args[0]
    assert reach.call_args_list[1].args == (step_team, tmp_path, ["roles/zone-v55.md", "bin/x.py"])
    assert reach.call_args_list[1].kwargs == {"base": "base"}
    assert steps.call_args.args[3] == ["roles/zone-v55.md", "bin/x.py"]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
