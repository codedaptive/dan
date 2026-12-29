# codechi:test zut
from pathlib import Path

import pytest

from dan.adapters.native_cli_probe import NativeCliProbe
from dan.fakes.proc import FakeProc
from dan.model.process import Result
from dan.team.team import Team
from dan.team.team_claude_child import launch_claude_child


@pytest.mark.parametrize("model,prompt", [
    pytest.param("claude-opus-5-5", "first: $HOME; $(not a command)", id="first"),
    pytest.param("claude-opus-5-5", "retry\nwith a newline", id="retry"),
    pytest.param("claude-haiku-4-5", "fallback -- literal", id="fallback"),
])
def test_launch_claude_child_detaches(tmp_path, team_inputs, model, prompt):
    team = Team(*team_inputs(tmp_path, env={"HOME": str(tmp_path)}, manifest={"harness": "codex"}))
    proc = FakeProc(team.ports.clock, files=team.ports.files)
    proc.programs["claude"] = lambda call: (0 if call.argv[1:] == ("--version",) else float("inf"), Result(0))
    team.proc = proc
    team.probe_factory = NativeCliProbe
    cwd = tmp_path / "folder with spaces"

    launch = launch_claude_child(team, "orc", model, prompt, cwd)

    assert launch.started
    assert launch.child_id
    assert Path(launch.report_file).is_absolute()
    children = [child for child in proc.processes.values() if child.invocation.argv[1:2] == ("-p",)]
    assert len(children) == 1
    child = children[0]
    assert child.invocation.argv == ("claude", "-p", "--model", model, "--", prompt)
    assert Path(child.invocation.cwd) == cwd
    assert child.invocation.new_session
    assert proc.pid_alive(next(pid for pid, value in proc.processes.items() if value is child))
