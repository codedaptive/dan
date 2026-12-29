# codechi:test rit
import io
import json
import os
import runpy
import sys
from functools import partial
from pathlib import Path
from types import SimpleNamespace

import pytest

import dan.team.team_claude_child as launcher
from dan.adapters.native_cli_probe import NativeCliProbe
from dan.adapters.proc import ProcAdapter
from dan.fakes.clock import FakeClock
from dan.fakes.proc import FakeProc
from dan.model.process import Result
from dan.program.hooks import LocalPorts
from dan.runtime.session import Session
team_env = runpy.run_path(Path(__file__).resolve().parents[2] / "tests/runtime/integration/test_zone_guard_team_env.py")["team_env"]


@pytest.mark.parametrize("case", ["real", "capture", "proc", "probe_factory"])
def test_claude_child_hook_composes_launcher(tmp_path, monkeypatch, capsys, case):
    repo, env = team_env(tmp_path, "lane")
    manifest = Path(env["CODETEAM_MANIFEST"])
    manifest.write_text('repo_name = "scratch"\nproduct = "product"\nbase = "main"\nharness = "codex"\n' + manifest.read_text())
    for key in list(os.environ):
        if key.startswith(("CODETEAM_", "CT_", "GIT_", "HERDR_")):
            monkeypatch.delenv(key)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    monkeypatch.chdir(repo)

    calls = []
    real_launcher = launcher.launch_claude_child
    if case != "capture":
        claude = str(tmp_path / "claude")
        monkeypatch.setenv("CODETEAM_CLAUDE_BIN", claude)
        proc = FakeProc(FakeClock())
        proc.programs[claude] = lambda invocation: (0, Result(0))
        monkeypatch.setattr(LocalPorts, "proc", None if case == "proc" else proc)
    if case == "probe_factory":
        monkeypatch.setattr("dan.adapters.native_cli_probe.NativeCliProbe", None)

    def launch_claude_child(team, parent_seat, model, prompt, cwd, deadline=None):
        calls.append((team, parent_seat, model, prompt, cwd))
        if case == "capture":
            return SimpleNamespace(started=True, child_id="child-42", report_file=tmp_path / "report.md", reason=None)
        if deadline is not None:
            return real_launcher(team, parent_seat, model, prompt, cwd, deadline=deadline)
        return real_launcher(team, parent_seat, model, prompt, cwd)

    monkeypatch.setattr(launcher, "launch_claude_child", launch_claude_child)

    payload = {"tool_name": "spawn_agent", "cwd": str(repo), "tool_input": {
        "agent_type": "worker", "model": "sonnet", "message": "Investigate the issue"}}
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
    hook = Path(__file__).resolve().parents[2] / "share/claude-hooks/agent-effort-guard.py"
    with pytest.raises(SystemExit) as exit_status:
        runpy.run_path(str(hook), run_name="__main__")
    output = capsys.readouterr()
    assert exit_status.value.code == 2
    assert output.out == ""
    assert len(calls) == 1
    team, parent, requested_model, prompt, cwd = calls[0]
    assert (parent, requested_model, prompt, cwd) == ("cli", "sonnet", "Investigate the issue", repo)
    if case in ("proc", "probe_factory"):
        assert getattr(team, case) is None
        assert "Refused" in output.err and "launcher" in output.err
        assert "started as claude -p" not in output.err
        return
    assert team.probe_factory is NativeCliProbe
    assert isinstance(team.post, partial)
    assert isinstance(team.post.func.__self__, Session)
    assert team.post.func == team.post.func.__self__.post
    assert team.post.args[0].manifest == manifest
    if case == "real":
        assert team.proc is proc
        assert "started as claude -p: child " in output.err, output.err
        invocations = [process.invocation for process in proc.processes.values()]
        assert [invocation.argv for invocation in invocations] == [
            (claude, "--version"),
            (claude, "-p", "--model", "sonnet", "--", "Investigate the issue"),
        ]
        assert invocations[1].cwd == str(repo)
        assert invocations[1].new_session
        assert str(team.dir / "claude-children") in output.err
        return
    assert isinstance(team.proc, ProcAdapter)
    assert "child-42" in output.err and str(tmp_path / "report.md") in output.err
