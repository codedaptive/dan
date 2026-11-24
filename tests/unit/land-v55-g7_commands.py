"""G7 reach and integration command contracts."""
import importlib
import re
import shlex
import subprocess
import sys

import pytest
from types import SimpleNamespace
from unittest.mock import Mock

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_g7_commands")


@pytest.fixture(autouse=True)
def no_checks(monkeypatch):
    monkeypatch.setattr(cl, "g7_check_step", Mock(return_value=None), raising=False)


def team_with_check(value=None):
    return SimpleNamespace(c=lambda key, default=None: value if key == "check" else default)


@pytest.mark.parametrize("zones,reached,slot,expected", [
    pytest.param(
        {"a": ["crates/a"], "b": ["crates/b"], "c": ["crates/c"]}, ["a", "b"], "make check",
        [("compile a, b (crates/a, crates/b)",
          "ZONE_CHECK=1 ZONE_CHECK_CMD='make check' {land} {manifest} g7-check a=crates/a b=crates/b")],
        id="several-folders"),
    pytest.param(
        {"a": ["crates/a"], "b": ["crates/a"], "c": ["crates/c"]}, ["a", "b", "c"], "make check",
        [("compile a, b, c (crates/a, crates/c)",
          "ZONE_CHECK=1 ZONE_CHECK_CMD='make check' {land} {manifest} g7-check a=crates/a b=crates/a c=crates/c")],
        id="shared-folder-combined"),
    pytest.param(
        {"a": ["crates/a"], "b": ["crates/a"]}, ["a", "b"], "make check",
        [("compile a, b (crates/a)", "ZONE_CHECK=1 ZONE_CHECK_CMD='make check' {land} {manifest} g7-check a=crates/a b=crates/a")],
        id="one-folder-two-zones"),
    pytest.param(
        {"a": ["crates/a"], "b": ["crates/b"]}, ["a", "b"], "",
        [("compile a (crates/a)", "ZONE_CHECK=1 ZONE_CHECK_CMD='' {land} {manifest} g7-check a=crates/a"),
         ("compile b (crates/b)", "ZONE_CHECK=1 ZONE_CHECK_CMD='' {land} {manifest} g7-check b=crates/b")],
        id="make-only"),
])
def test_g7_commands_one_check_for_reached_folders(monkeypatch, tmp_path, zones, reached, slot, expected):
    monkeypatch.undo()
    team = SimpleNamespace(
        zones=zones, manifest=tmp_path / "team manifest.toml", root=tmp_path,
        m={"env": {"ZONE_CHECK_CMD": slot}}, c=lambda key, default=None: default,
    )
    monkeypatch.setattr(cl, "reach", Mock(return_value=reached))
    monkeypatch.setattr(cl, "zone_steps", Mock(return_value=[]))
    monkeypatch.setattr(cl, "check_slot_command", Mock(return_value=slot), raising=False)
    monkeypatch.setattr(cl, "run", Mock(return_value=SimpleNamespace(returncode=0, stderr="")))
    paths = {"land": shlex.quote(str(cl.HERE / "codeteam-land")),
             "manifest": shlex.quote(str(team.manifest))}
    assert cl.g7_commands(team, tmp_path, "base", ["crates/a/src/x.rs"]) == [
        {"step": label, "command": "( export GROUP=integration CODETEAM_TEST_GROUP=integration; "
                                   + command.format(**paths) + "\n)"}
        for label, command in expected
    ]


@pytest.mark.parametrize("folders,command,output,attribution,call_args,directory,code,requests,forward_lines", [
    pytest.param(
        ["a=crates/a", "b=crates/b"], "make check",
        "error[E0425]: x\n --> crates/b/src/x.rs:3:1\n"
        + "".join(f"note: filler {i}\n" for i in range(45)),
        {"G7 check: fails in crates/b (b)"},
        ["sh", "-c", 'make check "$@"', "zone-check", "crates/a", "crates/b"], ".", 1, [], set(), id="folder-first-of-many"),
    pytest.param(
        ["a=crates/a", "b=crates/b"], "make check",
        "warning: unused\n --> crates/a/src/w.rs:1:1\nerror[E0425]: x\n --> crates/b/src/x.rs:3:1\n",
        {"G7 check: fails in crates/b (b)"},
        ["sh", "-c", 'make check "$@"', "zone-check", "crates/a", "crates/b"], ".", 1, [], set(), id="warning-not-blamed"),
    pytest.param(
        ["a=crates/a", "b=crates/b"], "make check",
        "warning: `x` generated 3 warnings\ncrates/a/src/y.rs:7 Reason: rule what (quality)\ntool-check: REFUSED\n",
        {"G7 check: fails in crates/a (a)"},
        ["sh", "-c", 'make check "$@"', "zone-check", "crates/a", "crates/b"], ".", 1, [], set(), id="tm-after-warnings"),
    pytest.param(
        ["a=crates/a", "b=crates/a", "c=crates/c"], "make check", "error: x\n --> crates/a/src/x.rs:1:1\n",
        {"G7 check: fails in crates/a (a, b)"},
        ["sh", "-c", 'make check "$@"', "zone-check", "crates/a", "crates/c"], ".", 1, [], set(), id="shared-folder"),
    pytest.param(
        ["a=crates/a", "b=crates/b"], "make check", "error: could not compile\n",
        {"G7 check: the failure names no reached folder: it is the batch's (a, b)"},
        ["sh", "-c", 'make check "$@"', "zone-check", "crates/a", "crates/b"], ".", 1,
        [("Orchestrator", ("fixed forward",))], {"G7 check: no squash lies on it: the batch lands through G8; zone/orc fixes it forward"}, id="batch"),
    pytest.param(
        ["a=crates/a", "b=crates/b"], "make check",
        "error[E0425]: x\n --> crates/a/src/x.rs:3:1\nerror[E0425]: y\n --> crates/c/src/y.rs:4:1\n",
        {"G7 check: fails in crates/a (a)"},
        ["sh", "-c", 'make check "$@"', "zone-check", "crates/a", "crates/b"], ".", 1,
        [("Coord-c", ("crates/c/src/y.rs:4", "fixed forward"))],
        {"G7 check: no squash lies on it: the batch lands through G8; zone/c fixes it forward"},
        id="mixed-reached-and-unreached"),
    pytest.param(
        ["a=crates/a", "b=crates/b"], "make check", "error[E0425]: x\n --> crates/c/src/x.rs:4:1\n",
        {"G7 check: the failure names no reached folder: it is the batch's (a, b)"},
        ["sh", "-c", 'make check "$@"', "zone-check", "crates/a", "crates/b"], ".", 1,
        [("Coord-c", ("crates/c/src/x.rs:4", "fixed forward"))],
        {"G7 check: no squash lies on it: the batch lands through G8; zone/c fixes it forward"}, id="batch-unreached-place"),
    pytest.param(
        ["a=crates/a", "b=crates/b"], "make check",
        "tool-check: REFUSED: the check could not run: tm exited 2\n",
        {"G7 check: the failure names no reached folder: it is the batch's (a, b)"},
        ["sh", "-c", 'make check "$@"', "zone-check", "crates/a", "crates/b"], ".", 2, [], set(),
        id="could-not-run"),
    pytest.param(
        ["a=crates/a"], "make check",
        "error: x\n --> crates/c/src/x.rs:4:1\n --> crates/b/src/y.rs:8:1\n --> crates/c/src/z.rs:9:1\n",
        {"G7 check: the failure names no reached folder: it is the batch's (a)"},
        ["sh", "-c", 'make check "$@"', "zone-check", "crates/a"], "crates/a", 1,
        [("Coord-c", ("crates/c/src/x.rs:4", "crates/c/src/z.rs:9", "fixed forward")),
         ("Coord-b", ("crates/b/src/y.rs:8", "fixed forward"))],
        {"G7 check: no squash lies on it: the batch lands through G8; zone/c fixes it forward",
         "G7 check: no squash lies on it: the batch lands through G8; zone/b fixes it forward"}, id="batch-multiple-owners"),
    pytest.param(
        ["a=crates/a"], "make check", "error: x\n --> crates/a/src/x.rs:2:1\n"
        + "".join(f"note: filler {i}\n" for i in range(45)),
        {"G7 check: fails in crates/a (a)"},
        ["sh", "-c", 'make check "$@"', "zone-check", "crates/a"], "crates/a", 1, [], set(), id="one-folder-long"),
    pytest.param(
        ["a=crates/a"], "", "error: x\n --> crates/a/src/x.rs:2:1\n",
        {"G7 check: fails in crates/a (a)"},
        ["make", "--no-print-directory", "check"], "crates/a", 1, [], set(), id="make-only"),
])
def test_cmd_g7_check(monkeypatch, capsys, folders, command, output, attribution, call_args, directory,
                      code, requests, forward_lines):
    monkeypatch.setenv("ZONE_CHECK_CMD", command)
    run = Mock(return_value=subprocess.CompletedProcess([], code, stdout=output))
    monkeypatch.setattr(cl.subprocess, "run", run)
    team = SimpleNamespace(zones={"a": ["crates/a"], "b": ["crates/b"], "c": ["crates/c"]},
                           c=lambda key, default=None: "Orchestrator" if key == "orchestrator" else default,
                           notify=Mock())
    with pytest.raises(SystemExit) as exit_info:
        cl.cmd_g7_check(team, SimpleNamespace(folders=folders))
    assert exit_info.value.code == code
    printed = capsys.readouterr().out
    assert printed.startswith(output)
    lines = printed.splitlines()
    assert {line for line in lines if line.startswith("G7 check: fails in")
            or "it is the batch's" in line} == attribution
    assert team.notify.call_count == len(requests)
    for call, (recipient, tokens) in zip(team.notify.call_args_list, requests):
        assert call.args[:2] == (recipient, "REQUEST")
        assert len(call.args) == 3 and not call.kwargs
        assert all(token in call.args[2] for token in tokens)
    printed_forward = [line for line in lines if line.startswith("G7 check: no squash lies on it:")]
    assert len(printed_forward) == len(forward_lines)
    assert set(printed_forward) == forward_lines
    assert re.fullmatch(r"G7 check: wall time \d+\.\d s", lines[-1])
    assert all(lines.index(line) < len(lines) - 1 for line in attribution)
    run.assert_called_once()
    call = run.call_args
    assert call.args[0] == call_args
    assert call.kwargs["env"]["DIR"] == directory
    assert call.kwargs["stdout"] == subprocess.PIPE
    assert call.kwargs["stderr"] == subprocess.STDOUT
    assert call.kwargs["text"] is True


def test_empty_paths_skip_reach_and_steps(monkeypatch, tmp_path, capsys):
    reach, steps = Mock(), Mock()
    monkeypatch.setattr(cl, "reach", reach)
    monkeypatch.setattr(cl, "zone_steps", steps)
    assert cl.g7_commands(object(), tmp_path, "base", []) == []
    assert capsys.readouterr().out == "G7: no integration tests reach this landing\n"
    reach.assert_not_called()
    steps.assert_not_called()
    cl.g7_check_step.assert_not_called()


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
    monkeypatch.setattr(cl, "g7_check_step", Mock(return_value=[("check app", "check-command")]), raising=False)
    monkeypatch.setattr(cl, "zone_steps", Mock(return_value=[("test app", "test-command")]))
    assert cl.g7_commands(team_with_check(), tmp_path, "base", ["app/a.py"]) == [
        {"step": "check app", "command": "( export GROUP=integration CODETEAM_TEST_GROUP=integration; check-command\n)"},
        {"step": "test app", "command": "( export GROUP=integration CODETEAM_TEST_GROUP=integration; test-command\n)"},
    ]
    output = capsys.readouterr().out
    assert str(tmp_path) in output
    assert output.index("check-command") < output.index("test-command")
    for token in ("<path>:<line>", "land-verdict fail", "--failure", "the check could not run:"):
        assert token in output


def test_check_only_is_returned(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cl, "reach", Mock(return_value=["app"]))
    monkeypatch.setattr(cl, "g7_check_step", Mock(return_value=[("check app", "check-command")]), raising=False)
    monkeypatch.setattr(cl, "zone_steps", Mock(return_value=[]))
    assert cl.g7_commands(team_with_check(), tmp_path, "base", ["app/a.py"]) == [
        {"step": "check app", "command": "( export GROUP=integration CODETEAM_TEST_GROUP=integration; check-command\n)"}]
    assert "no integration tests reach" not in capsys.readouterr().out


def test_empty_land_check_disables_check_slot(monkeypatch, tmp_path):
    monkeypatch.setattr(cl, "reach", Mock(return_value=["app"]))
    monkeypatch.setattr(cl, "zone_steps", Mock(return_value=[]))
    assert cl.g7_commands(team_with_check(""), tmp_path, "base", ["app/a.py"]) == []
    cl.g7_check_step.assert_not_called()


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
    cl.g7_check_step.assert_called_once_with(team, tmp_path, ["app", "cli", "zone"])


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
