# codechi:test zit
"""Run the dirty folders gate of agent-effort-guard at lead start and inspect its answer and records."""
import json
from pathlib import Path
from types import SimpleNamespace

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
    unreadable = {
        "unreadable-folder": ("old-req.landed.json",),
        "unreadable-missing": ("missing.retired.json", "other.json"),
        "already-logged": ("old-req.landed.json",),
        "dirty-log-unwritable": ("old-req.landed.json",),
    }.get(state, ())
    scan = DirtyScan(
        (DirtyFolder(folder, "unreadable-record", "make zone-clean"),)
        if state in ("unreadable-folder", "dirty-log-unwritable") else (), unreadable
    )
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
        if state in ("unreadable-folder", "dirty-log-unwritable"):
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
    if state in ("dirty-log-unwritable", "unreadable-folder"):
        assert result.stdout
        output = json.loads(result.stdout)
        assert set(output) == {"hookSpecificOutput"}
        hook = output["hookSpecificOutput"]
        assert set(hook) == {"hookEventName", "permissionDecision", "permissionDecisionReason"}
        assert hook["hookEventName"] == "PreToolUse"
        assert hook["permissionDecision"] == "deny"
        lines = hook["permissionDecisionReason"].splitlines()
        assert any(folder in line and "unreadable-record" in line and "make zone-clean" in line for line in lines)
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


@pytest.mark.parametrize("tool", ["Agent", "Task", "spawn_agent", "collaborationspawn_agent"])
@pytest.mark.parametrize("lead_zone, entries, denied, notices", [
    pytest.param("hooks", (("hooks", "request-0", None),), False, (), id="joined-pending-tests"),
    pytest.param("shared", (("orc", "spec-agy-grok-drivers", None),), False, (),
                 id="joined-cross-lane-retirement"),
    pytest.param("hooks", (("hooks", "request-0", ("push-pending", None, None)),), False, (),
                 id="joined-pending-verified-push"),
    pytest.param("hooks", (("hooks", "request-0", ("failed", "tests", "proof-failed")),
                           ("hooks", "request-1", ("failed", "review", "review-failed"))), False,
                 (("orc", "hooks", "request-0", "failed", "tests", "proof-failed"),
                  ("orc", "hooks", "request-1", "failed", "review", "review-failed")), id="failed-landing"),
    pytest.param("hooks", (("hooks", "request-0", ("published", None, None)),), True,
                 (("hooks", "hooks", "request-0", "published", None, None),), id="published-same-owner"),
    pytest.param("hooks", (("loop", "request-0", ("published", None, None)),), False,
                 (("loop", "loop", "request-0", "published", None, None),), id="published-other-owner"),
    pytest.param("hooks", (("hooks", "retired-unjoined", None),), True,
                 (("hooks", "hooks", "retired-unjoined", "retired", None, None),), id="retired-same-owner"),
    pytest.param("hooks", (("loop", "retired-unjoined", None),), False,
                 (("loop", "loop", "retired-unjoined", "retired", None, None),), id="retired-other-owner"),
    pytest.param("hooks", (("hooks", "request-0", None), ("loop", "request-1", ("published", None, None)),
                           ("loop", "request-1-retired", None), ("orc", "retired-unjoined", None)), False,
                 (("loop", "loop", "request-1", "published", None, None),
                  ("loop", "loop", "request-1-retired", "retired", None, None),
                  ("orc", "orc", "retired-unjoined", "retired", None, None)), id="mixed-other"),
    pytest.param("hooks", (("hooks", "request-0", ("push-pending", None, None)),
                           ("hooks", "request-1", ("published", None, None))), True,
                 (("hooks", "hooks", "request-1", "published", None, None),), id="mixed-same"),
])
def test_dirty_folders_gate_lifecycle(tmp_path, tool, lead_zone, entries, denied, notices):
    from dan.failures.read_faults import read_faults
    from dan.model.process import Result
    from dan.paths.fault_log import fault_log_path
    from dan.program.hooks import lead_dirty_folders

    records = tmp_path / "team/land/wo"
    folders = {(zone, request): str(tmp_path / "team/wo" / zone / request.removesuffix("-retired"))
               for zone, request, _ in entries}
    observations = {(zone, request): observation for zone, request, observation in entries}
    observed = []
    publication = SimpleNamespace(observe=lambda zone, request: (
        observed.append((zone, request)), observations.get((zone, request)))[1])
    factory_calls = []

    def factory(files, team_root):
        factory_calls.append((files, team_root))
        return publication

    codex = tool not in ("Agent", "Task")
    task = "shared-agy-grok-drivers" if lead_zone == "shared" else "A task description"
    base = ({"agent_type": "request-lead", "task_name": task, "message": "Do the task"}
            if codex else payload("request-lead", description=task)["tool_input"])
    data = {"session_id": "session-123", "tool_name": tool, "tool_input": base}
    manifest = str(tmp_path / "team/manifest.toml")

    def prepare(ctx):
        ctx.ports.proc.programs[str(tmp_path / "ct/v2/bin/codeteam2")] = lambda invocation: (0.0, Result(0, b""))
        ctx.ports.files.ensure_folder(records)
        prepared = set()
        for (zone, request), folder in folders.items():
            if folder not in prepared:
                ctx.ports.files.ensure_folder(Path(folder) / "__pycache__")
                ctx.ports.git.init(folder)
                prepared.add(folder)
            retired = request == "retired-unjoined" or request.endswith("-retired")
            ctx.ports.files.write_text(records / f"{request}{'.retired' if retired else ''}.json", json.dumps({
                "tree": folder, "zone": zone, **({} if retired else {"joined": 1}),
            }))

    result = run_hook(tmp_path, data, dirty_folders=lead_dirty_folders(factory), prepare=prepare,
                      env={env_name("CODETEAM_SWT"): str(tmp_path / "team/workcrews" / lead_zone / "checkout"),
                           env_name("CODETEAM_ZONE"): lead_zone, env_name("CODETEAM_MANIFEST"): manifest})
    assert result.returncode == 0
    assert factory_calls == [(result.files, tmp_path / "team")]
    hook = json.loads(result.stdout).get("hookSpecificOutput", {}) if result.stdout else {}
    assert (hook.get("permissionDecision") == "deny") is denied
    invocations = [p.invocation for p in result.proc.processes.values()]
    assert len(invocations) == len(notices)
    for recipient, zone, request, outcome, step, reason in notices:
        folder = folders[zone, request]
        matching = [p for p in invocations if len(p.argv) == 8 and p.argv[6] == recipient and folder in p.argv[7]
                    and (outcome == "failed" and step in p.argv[7].replace(folder, "")
                         and reason in p.argv[7].replace(folder, "")
                         or outcome == "published" and "publish" in p.argv[7].replace(folder, "").lower()
                         or outcome == "retired" and "retir" in p.argv[7].replace(folder, "").lower())]
        assert len(matching) == 1
        invocation = matching[0]
        assert invocation.argv[0].endswith("v2/bin/codeteam2")
        assert list(invocation.argv[1:7]) == ["say", manifest, "general", "ccdan", "NOTE", recipient]
        assert invocation.new_session
        if outcome == "retired":
            assert "publish" not in invocation.argv[7].replace(folder, "").lower()
        if outcome in ("published", "retired"):
            assert "make zone-clean" in invocation.argv[7].replace(folder, "")
    visible = "\n".join((hook.get("permissionDecisionReason", ""), hook.get("additionalContext", ""), result.stderr))
    for zone, request, observation in entries:
        folder = folders[zone, request]
        assert folder in visible
        assert any(folder in line and "build-output:__pycache__" in line.replace(folder, "")
                   for line in visible.splitlines())
        retired = request == "retired-unjoined" or request.endswith("-retired")
        published = observation is not None and observation[0] == "published"
        if retired or published:
            output = hook.get("permissionDecisionReason", "") if zone == lead_zone else result.stderr
            lines = output.splitlines()
            if zone == lead_zone:
                assert any(f"{folder}:" in line and "build-output:__pycache__" not in line.replace(folder, "")
                           and "make zone-clean" in line.replace(folder, "") for line in lines)
            elif published:
                assert any(line.startswith(f"{folder}:") and "build-output:__pycache__" not in line.replace(folder, "")
                           and zone in line[len(folder) + 1:].split() and "make zone-clean" in line.replace(folder, "")
                           for line in lines)
            else:
                assert any(line.startswith(f"{folder}:") and "retired-before-join" in line.replace(folder, "")
                           and (len(entries) != 1 or "build-output:__pycache__" not in line.replace(folder, ""))
                           and (len(entries) != 1 or "make zone-clean" not in line.replace(folder, ""))
                           for line in lines)
            assert any(f"{folder}:" in line and "build-output:__pycache__" in line.replace(folder, "")
                       and ("make zone-clean" in line.replace(folder, "") if zone == lead_zone or published
                            else len(entries) != 1 or "make zone-clean" not in line.replace(folder, ""))
                       for line in lines)
            if retired and zone != lead_zone and len(entries) == 1:
                assert not any(line.startswith(f"{folder}:") and "build-output:__pycache__" not in line.replace(folder, "")
                               and "make zone-clean" in line.replace(folder, "") for line in lines)
                assert not any(f"{folder}:" in line and "build-output:__pycache__" in line.replace(folder, "")
                               and "make zone-clean" in line.replace(folder, "") for line in lines)
            if retired:
                assert (zone, request) not in observed
        elif observation is None or observation[0] in ("push-pending", "failed"):
            assert not any(folder in line and "make zone-clean" in line.replace(folder, "")
                           for line in visible.splitlines())
        if observation is not None and observation[0] == "failed":
            assert any(folder in line and observation[1] in line.replace(folder, "")
                       and observation[2] in line.replace(folder, "") for line in visible.splitlines())
            log = fault_log_path(tmp_path / "home")
            assert read_faults(result.files, log, 0, float("inf")) == []
            assert not result.files.exists(log)
