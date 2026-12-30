# codechi:test zit
from dataclasses import replace
from functools import partial
import json
from pathlib import Path
import shlex
from uuid import UUID
from unittest.mock import create_autospec

import pytest

from dan.failures.parse_fault_line import parse_fault_line
from dan.model.process import Result
from dan.model.scheduler import START_GRACE_S
from dan.paths.fault_log import fault_log_path
from dan.team.team import Team
from dan.testing.scheduler_panes import FakeHerdr
from dan.testing.team import SAVE_PUSH_OFF
from loop_support import make_runtime


@pytest.mark.parametrize("harness,model,case,resume", [
    pytest.param("agy", "gemini-helium-high", "available", False, id="agy-fresh"),
    pytest.param("agy", "gemini-helium-high", "available", True, id="agy-resume"),
    pytest.param("grok", "grok-4.7", "available", False, id="grok-fresh"),
    pytest.param("grok", "grok-4.7", "available", True, id="grok-resume"),
    pytest.param("agy", "gemini-helium-high", "missing", False, id="agy-missing"),
    pytest.param("agy", "gemini-helium-high", "failing", False, id="agy-failing"),
    pytest.param("grok", "grok-4.7", "missing", False, id="grok-missing"),
    pytest.param("grok", "grok-4.7", "failing", False, id="grok-failing"),
    pytest.param("agy", "gpt-5.4", "route", False, id="agy-incompatible-model"),
    pytest.param("grok", "gemini-helium-high", "route", False, id="grok-incompatible-model"),
    pytest.param("unknown-native", "grok-4.7", "unknown", False, id="unknown-harness"),
])
def test_start_native(tmp_path, team_inputs, harness, model, case, resume):
    team = Team(*team_inputs(tmp_path, lanes=["a"], cfg={"lane_model": model},
                             manifest={"lanes": [{"name": "a", "path": ".", "harness": harness}]}),
                SAVE_PUSH_OFF)
    files = team.ports.files
    session = team.session("a")
    files.ensure_folder(session.cwd / ".claude")
    files.ensure_folder(team.home / "roles")
    files.write_text(team.home / "roles" / "a.md", "synthetic role")
    panes, logs = FakeHerdr({}), []
    rt = make_runtime(team, log=logs.append, herdr=panes)
    home = tmp_path / "home"
    rt.ports = replace(rt.ports, files=files, clock=team.ports.clock,
                       child_env=partial(dict, HOME=str(home), PATH="/synthetic/bin"))
    rt.files, rt.clock = files, team.ports.clock
    binary = str(home / "recorded" / harness)
    old_sid = "12345678-1234-4234-8234-123456789abc"
    reason = {"missing": "binary-missing", "failing": "version-failed"}.get(case)
    team.native_pilot_binary = create_autospec(lambda harness, record_path: None, return_value=binary,
        side_effect=ValueError(f"{harness}-unavailable: {reason}") if reason else None)
    team.native_launch_argv = create_autospec(lambda binary, folder, selection, thread_id=None: None, return_value={
        ("agy", False): [binary, "--model", model],
        ("agy", True): [binary, "--model", model, "--conversation", old_sid],
        ("grok", False): [binary, "--model", model, "--cwd", str(session.cwd)],
        ("grok", True): [binary, "--model", model, "--cwd", str(session.cwd), "--resume", old_sid],
    }.get((harness, resume)))
    state = {"a": {"sid": old_sid}} if resume else {}
    mid = rt.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "First native task")
    started = rt.start(session, state, resume=resume)
    if case != "available":
        assert started is False
        assert panes.pane_calls == [] and panes.runs == []
        assert rt.store.get(mid)["state"] != "delivered"
        faults = files.read_text(fault_log_path(str(home))).splitlines()
        assert len(faults) == 1
        fault = parse_fault_line(faults[0])
        assert fault is not None
        if case == "unknown":
            assert "unknown" in fault.reason.lower()
            assert harness in fault.reason
            assert model in fault.reason
        elif case == "route":
            assert f"{model} cannot run on {harness}" in fault.reason
        else:
            assert f"{harness}-unavailable: {reason}" in fault.reason
            assert team.native_pilot_binary.call_count == 1
        assert team.native_launch_argv.call_count == 0
        assert any(fault.reason in line for line in logs)
        return
    assert started is True
    assert team.native_pilot_binary.call_count == 1
    pilot_harness, record_path = team.native_pilot_binary.call_args.args
    assert pilot_harness.value == harness
    assert record_path == home / ".codeteam" / "install.toml"
    assert team.native_launch_argv.call_count == 1
    argv_binary, folder, selection, *thread = team.native_launch_argv.call_args.args
    assert (argv_binary, folder, selection.harness.value, selection.model) == (binary, str(session.cwd), harness, model)
    assert thread == [old_sid if resume else None]
    assert len(panes.runs) == 1
    script = team.dir / "launch" / "a.sh"
    assert panes.runs[0][1] == f"bash {script}"
    argv = shlex.split(files.read_text(script).split("\nexec ", 1)[1])
    assert argv[:3] == [binary, "--model", model]
    assert "-p" not in argv and "--single" not in argv
    assert not any(arg == "--profile" or arg.startswith("--profile=") for arg in argv)
    if harness == "agy":
        assert argv[argv.index("--model") + 1] == "gemini-helium-high"
        assert argv[argv.index("--log-file") + 1]
        assert not any(arg == "--cwd" or arg.startswith("--cwd=") for arg in argv)
        prompt = argv[argv.index("-i") + 1]
    else:
        assert argv[argv.index("--model") + 1] == "grok-4.7"
        assert argv.count("--cwd") == 1
        assert argv[argv.index("--cwd") + 1] == str(session.cwd)
        prompt = argv[-1]
        if not resume:
            sid = argv[argv.index("-s") + 1]
            assert str(UUID(sid)) == sid
            assert state["a"]["sid"] == sid
    assert "First native task" in prompt
    assert rt.store.get(mid)["state"] == "delivered"
    if resume:
        flag = "--conversation" if harness == "agy" else "--resume"
        assert argv[argv.index(flag) + 1] == old_sid
        if harness == "grok":
            assert argv.index("--cwd") < argv.index("--resume")
        assert state["a"]["sid"] == old_sid
    else:
        assert "--conversation" not in argv and "--resume" not in argv


@pytest.mark.parametrize("harness,selected,reported,echo,continues,fault_model,evidence", [
    pytest.param("grok", "grok-4.7", "grok-4.7", None, True, None, None, id="grok-matching"),
    pytest.param("grok", "grok-4.7", "gpt-5.4", None, False, "gpt-5.4", None, id="grok-wrong-model"),
    pytest.param("grok", "grok-4.7", None, None, False, "no model reported", None, id="grok-no-proof"),
    pytest.param("agy", "gemini-helium-high", None, None, False, "no model reported", None, id="agy-no-proof"),
    pytest.param("agy", "gemini-helium-high", None, "gemini-helium-high", True, None,
                 "selection-echo", id="agy-matching-echo"),
    pytest.param("agy", "gemini-helium-high", None, "gemini-other", False, "gemini-other", None,
                 id="agy-wrong-echo"),
    pytest.param("agy", "gemini-helium-high", "gemini-helium-high", "gemini-other", True, None, None,
                 id="agy-answer-overrides-wrong-echo"),
    pytest.param("agy", "gemini-helium-high", "gemini-other", "gemini-helium-high", False, "gemini-other", None,
                 id="agy-wrong-answer-overrides-echo"),
])
def test_native_first_turn(tmp_path, team_inputs, harness, selected, reported, echo, continues, fault_model, evidence):
    from dan.scheduler.native_first_turn import native_first_turn

    team = Team(*team_inputs(tmp_path, lanes=["a"], cfg={"lane_model": selected},
                             manifest={"lanes": [{"name": "a", "path": ".", "harness": harness}]}),
                SAVE_PUSH_OFF)
    files, session = team.ports.files, team.session("a")
    files.ensure_folder(session.cwd / ".claude")
    files.ensure_folder(team.home / "roles")
    files.write_text(team.home / "roles" / "a.md", "synthetic role")
    home = tmp_path / "home"
    binary = str(home / ".local" / "bin" / harness)
    team.native_pilot_binary = create_autospec(lambda harness, record_path: None, return_value=binary)
    team.native_launch_argv = create_autospec(lambda binary, folder, selection, thread_id=None: None, return_value={
        "agy": [binary, "--model", selected],
        "grok": [binary, "--model", selected, "--cwd", str(session.cwd)],
    }[harness])
    logs, panes, calls = [], FakeHerdr({}), []
    rt = make_runtime(team, log=logs.append, herdr=panes)
    rt.ports = replace(rt.ports, files=files, clock=team.ports.clock,
                       child_env=partial(dict, HOME=str(home), PATH="/synthetic/bin"))
    rt.files, rt.clock = files, team.ports.clock

    def native_cli(request):
        calls.append(request.argv)
        if "usage" in request.argv:
            usage = {reported: {"inputTokens": 1}} if reported else {}
            return 0, Result(0, json.dumps({"session": {"modelUsage": usage}}).encode())
        return 0, Result(0)

    rt.ports.proc.programs[harness] = native_cli
    rt.ports.proc.programs[binary] = native_cli
    state = {}
    assert rt.start(session, state)
    assert team.native_pilot_binary.call_count == 1
    assert team.native_launch_argv.call_count == 1
    script = team.dir / "launch" / "a.sh"
    argv = shlex.split(files.read_text(script).split("\nexec ", 1)[1])
    sid = "12345678-1234-4234-8234-123456789abc"
    if harness == "agy":
        log_path = Path(argv[argv.index("--log-file") + 1])
        files.write_text(log_path, f"Created conversation {sid}\n" +
                         (f"Resolving model {echo}\n" if echo else ""))
    else:
        sid = argv[argv.index("-s") + 1]
        assert str(UUID(sid)) == sid
        log_path = None

    kwargs = {"agy_report": lambda log: reported} if harness == "agy" and reported else {}
    assert native_first_turn(rt, session, state["a"], **kwargs) is continues
    assert state["a"]["sid"] == sid
    assert state["a"]["native_model"].get("evidence_kind") == evidence
    if harness == "agy" and echo == "gemini-other" and not reported:
        assert "evidence_kind" not in state["a"]["native_model"]
    if harness == "grok":
        assert any(call[0] == binary and list(call[1:3]) == ["usage", sid] for call in calls)
    if not continues:
        faults = files.read_text(fault_log_path(str(home))).splitlines()
        assert len(faults) == 1
        fault = parse_fault_line(faults[0])
        assert fault is not None
        assert fault_model in fault.reason
    if not continues:
        return
    team.save_state(state)
    team.ports.clock.sleep(START_GRACE_S + 1)
    team.native_launch_argv.return_value = {
        "agy": [binary, "--model", selected, "--conversation", sid],
        "grok": [binary, "--model", selected, "--cwd", str(session.cwd), "--resume", sid],
    }[harness]
    assert rt.start(session, state, resume=True)
    assert team.native_pilot_binary.call_count == 2
    assert team.native_launch_argv.call_count == 2
    assert team.native_launch_argv.call_args.args[3] == sid
    resumed = shlex.split(files.read_text(script).split("\nexec ", 1)[1])
    flag = "--conversation" if harness == "agy" else "--resume"
    assert resumed[resumed.index(flag) + 1] == sid


@pytest.mark.parametrize("harness", ["agy", "grok"])
def test_deliver_native(scenario, harness):
    team, herdr, store, rt = scenario
    team.data.manifest["lanes"] = [{"name": "a", "harness": harness}]
    mid = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "Native follow-up")
    rt.deliver(team.session("a"), mid, team.state)
    assert store.get(mid)["state"] == "delivered"
    assert "Native follow-up" in team.state["a"]["sent_text"]
    assert herdr.typed == [("a", team.state["a"]["sent_text"])]
    assert herdr.keys == [("p-a", "enter")]
    assert herdr.prompts == []
    assert not rt.ports.proc.processes
