# codechi:test zit
"""Run the dirty folders gate of agent-effort-guard at lead start and inspect its answer and records."""
import json

import pytest

from dan.paths.env_name import env_name
from test_agent_effort_guard_support import LOG_SUFFIX, assert_kept_row, assert_updated, dropped_row, payload, run_hook


def dirty_check(scan, calls, error=False):
    def check(files, git, records):
        calls.append(records)
        if error:
            raise OSError("check failed")
        return scan
    return check


@pytest.mark.parametrize("tool", ["Agent", "Task", "spawn_agent", "collaborationspawn_agent"])
@pytest.mark.parametrize("agent, fields, state", [
    pytest.param("request-lead", {}, "dirty", id="dirty"),
    pytest.param("request-lead", {}, "dirty-log-unwritable", id="dirty-log-unwritable"),
    pytest.param("request-lead", {}, "clean", id="clean"),
    pytest.param("request-lead", {}, "unreadable-folder", id="unreadable-folder"),
    pytest.param("request-lead", {}, "unreadable-missing", id="unreadable-missing"),
    pytest.param("request-lead", {}, "already-logged", id="already-logged"),
    pytest.param("request-lead", {}, "error", id="error"),
    pytest.param("port-coder-1", {"model": "fable", "effort": "high"}, "drop", id="other-agent"),
    pytest.param("bakeoff-worker", {"model": "fable", "effort": "high"}, "kept", id="bakeoff"),
])
def test_dirty_folders_gate(tmp_path, tool, agent, fields, state):
    from dan.failures.format_fault_line import format_fault_line
    from dan.failures.read_faults import read_faults
    from dan.model.dirty_folder import DirtyFolder
    from dan.model.dirty_scan import DirtyScan
    from dan.model.fault_record import FaultRecord
    from dan.model.process import Result
    from dan.paths.fault_log import fault_log_path

    records = tmp_path / "team/land/wo"
    folder = str(tmp_path / "team/wo/hooks/old-req")
    dirty = (
        DirtyFolder(folder, "on-disk-after-landed", "make zone-clean"),
        DirtyFolder(str(tmp_path / "team/wo/hooks/x/__pycache__"), "build-output __pycache__", "make zone-clean"),
    )
    unreadable = {
        "unreadable-folder": ("old-req.landed.json",),
        "unreadable-missing": ("missing.retired.json", "other.json"),
        "already-logged": ("old-req.landed.json",),
        "dirty-log-unwritable": ("old-req.landed.json",),
    }.get(state, ())
    scan = DirtyScan(dirty if state in ("dirty", "dirty-log-unwritable") else (
        (DirtyFolder(folder, "unreadable-record", "make zone-clean"),) if state == "unreadable-folder" else ()
    ), unreadable)
    calls = []
    codex = tool not in ("Agent", "Task")
    base = ({"agent_type": agent, "task_name": "A task description", "message": "Do the task"} if codex
            else payload(agent)["tool_input"])
    fields = {key: ("gpt-5.5" if codex and key == "model" else value) for key, value in fields.items()}
    given = {("reasoning_effort" if codex and key == "effort" else key): value for key, value in fields.items()}
    data = {"session_id": "session-123", "tool_name": tool, "tool_input": {**base, **given}}
    manifest = str(tmp_path / "team/manifest.toml")

    def prepare(ctx):
        ctx.ports.proc.programs[str(tmp_path / "ct/v2/bin/codeteam2")] = lambda invocation: (0.0, Result(0, b""))
        if state == "unreadable-folder":
            ctx.ports.files.ensure_folder(folder)
        if state == "dirty-log-unwritable":
            log = fault_log_path(tmp_path / "home")
            ctx.ports.files.ensure_folder(log.parent.parent)
            ctx.ports.files.write_text(log.parent, "blocked")
        if state == "already-logged":
            log = fault_log_path(tmp_path / "home")
            ctx.ports.files.ensure_folder(log.parent)
            ctx.ports.files.append(log, format_fault_line(FaultRecord(
                1764990000.0, "ccdan", "unknown", "unreadable-record", str(records / "old-req.landed.json"), 0.0
            )), mode=0o600, locked=True)

    result = run_hook(tmp_path, data, dirty_folders=dirty_check(scan, calls, state == "error"), prepare=prepare,
                      env={env_name("CODETEAM_SWT"): str(tmp_path / "team/workcrews/hooks/checkout"),
                           env_name("CODETEAM_MANIFEST"): manifest})
    assert result.returncode == 0
    assert calls == ([tmp_path / "team/land/wo"] if agent == "request-lead" else [])
    if state in ("dirty", "dirty-log-unwritable", "unreadable-folder"):
        assert result.stdout
        output = json.loads(result.stdout)
        assert set(output) == {"hookSpecificOutput"}
        hook = output["hookSpecificOutput"]
        assert set(hook) == {"hookEventName", "permissionDecision", "permissionDecisionReason"}
        assert hook["hookEventName"] == "PreToolUse"
        assert hook["permissionDecision"] == "deny"
        lines = hook["permissionDecisionReason"].splitlines()
        expected = [(folder, "on-disk-after-landed"),
                    (str(tmp_path / "team/wo/hooks/x/__pycache__"), "build-output __pycache__")] if state in ("dirty", "dirty-log-unwritable") else [
                        (folder, "unreadable-record")]
        assert all(any(name in line and why in line and "make zone-clean" in line for line in lines)
                   for name, why in expected)
        if state == "dirty-log-unwritable":
            assert len({next(i for i, line in enumerate(lines) if name in line and why in line
                             and "make zone-clean" in line) for name, why in expected}) == len(expected)
    elif state == "drop":
        assert_updated(result, base)
        rows = dropped_row(result, tmp_path)
        assert len(rows) == 1
        assert rows[0]["agent"] == agent
        assert rows[0]["set"] == fields
        assert rows[0]["action"] == "dropped"
    else:
        assert result.stdout == ""
        if state == "kept":
            assert_kept_row(result, tmp_path / "ct" / LOG_SUFFIX, fields["model"], "high", "kept")

    if state in ("error", "dirty-log-unwritable"):
        assert len(result.stderr.splitlines()) == 1
    if state == "error":
        assert "check failed" in result.stderr
    log = fault_log_path(tmp_path / "home")
    faults = read_faults(result.files, log, 0, float("inf"))
    expected_faults = [("ccdan", "unreadable-record", str(records / name)) for name in unreadable]
    if state == "dirty-log-unwritable":
        expected_faults = []
    if state == "error":
        expected_faults = [("ccdan", "dirty-folders-check", str(records))]
    assert [(f.tool, f.reason, f.folder) for f in faults] == expected_faults
    if expected_faults:
        assert len(result.files.read_text(log).splitlines()) == len(expected_faults)
    else:
        assert not result.files.exists(log)
    if state == "already-logged":
        assert faults[0].time == 1764990000.0
    invocations = [p.invocation for p in result.proc.processes.values()]
    expected_notes = () if state in ("already-logged", "dirty-log-unwritable") else unreadable
    assert len(invocations) == len(expected_notes)
    for name in expected_notes:
        matching = [p for p in invocations if len(p.argv) == 8 and str(records / name) in p.argv[7]]
        assert len(matching) == 1
        invocation = matching[0]
        argv = invocation.argv
        assert argv[0].endswith("v2/bin/codeteam2")
        assert list(argv[1:6]) == ["say", manifest, "general", "ccdan", "NOTE"]
        assert argv[6] == ("hooks" if state == "unreadable-folder" else "orc")
        assert invocation.new_session
