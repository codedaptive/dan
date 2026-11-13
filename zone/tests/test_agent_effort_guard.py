import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace

import pytest


REPO = Path(__file__).resolve().parents[2]
HOOK = REPO / "share" / "claude-hooks" / "agent-effort-guard.py"
LOG_SUFFIX = Path("scratchpad/usage/agent-effort-guard.log")


def run_hook(tmp_path, payload, *, hook=HOOK, codeteam_home=True, raw=False):
    env = os.environ.copy()
    env["HOME"] = str(tmp_path / "home")
    if codeteam_home:
        env["CODETEAM_HOME"] = str(tmp_path / "ct")
    else:
        env.pop("CODETEAM_HOME", None)
    return subprocess.run(
        [sys.executable, str(hook)],
        input=payload if raw else json.dumps(payload),
        capture_output=True,
        text=True,
        env=env,
    )


def payload(agent, **fields):
    return {
        "session_id": "session-123",
        "tool_name": "Agent",
        "tool_input": {
            "subagent_type": agent,
            "description": "A task description",
            "prompt": "Do the task",
            **fields,
        },
    }


def read_rows(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines()]


def assert_updated(result, expected):
    assert result.returncode == 0
    output = json.loads(result.stdout)
    assert set(output) == {"hookSpecificOutput"}
    hook_output = output["hookSpecificOutput"]
    assert set(hook_output) == {
        "hookEventName", "permissionDecision", "permissionDecisionReason", "updatedInput"
    }
    assert hook_output["hookEventName"] == "PreToolUse"
    assert hook_output["permissionDecision"] == "allow"
    assert isinstance(hook_output["permissionDecisionReason"], str)
    assert hook_output["updatedInput"] == expected


def assert_kept_row(path, model, effort, effort_action):
    rows = read_rows(path)
    assert len(rows) == 1
    row = rows[0]
    assert isinstance(row.pop("t"), str)
    assert row == {
        "session": "session-123",
        "agent": "bakeoff-worker",
        "description": "A task description",
        "model": model,
        "action": "kept",
        "effort": effort,
        "effort_action": effort_action,
    }


def legacy_log(tmp_path):
    return tmp_path / "home" / "devlop" / "codeteam" / LOG_SUFFIX


def dropped_row(tmp_path):
    assert not legacy_log(tmp_path).exists()
    return read_rows(tmp_path / "ct" / LOG_SUFFIX)


def test_bakeoff_model_and_effort_are_kept(tmp_path):
    result = run_hook(tmp_path, payload("bakeoff-worker", model="fable", effort="high"))
    assert result.returncode == 0
    assert result.stdout == ""
    assert_kept_row(tmp_path / "ct" / LOG_SUFFIX, "fable", "high", "kept")


@pytest.mark.parametrize("effort", ["medium", "high", "xhigh"])
def test_bakeoff_allowed_effort_is_kept(tmp_path, effort):
    result = run_hook(tmp_path, payload("bakeoff-worker", model="fable", effort=effort))
    assert result.returncode == 0
    assert result.stdout == ""
    assert_kept_row(tmp_path / "ct" / LOG_SUFFIX, "fable", effort, "kept")


@pytest.mark.parametrize("effort", ["low", "max", "High"])
def test_bakeoff_other_effort_is_dropped(tmp_path, effort):
    result = run_hook(tmp_path, payload("bakeoff-worker", model="fable", effort=effort))
    assert_updated(result, {
        "subagent_type": "bakeoff-worker", "description": "A task description",
        "prompt": "Do the task", "model": "fable",
    })
    assert_kept_row(tmp_path / "ct" / LOG_SUFFIX, "fable", effort, "dropped")


@pytest.fixture
def effort_guard(monkeypatch):
    monkeypatch.syspath_prepend(str(HOOK.parent))
    spec = importlib.util.spec_from_file_location("agent_effort_guard", HOOK)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_bakeoff_dropped_effort_without_model_reason(effort_guard, monkeypatch, capsys):
    rows = []
    monkeypatch.setattr(effort_guard, "append_row", rows.append)
    data = payload("bakeoff-worker", effort="low")
    effort_guard.start_bakeoff(data["tool_input"], data["session_id"], "fixed-time")
    result = SimpleNamespace(returncode=0, stdout=capsys.readouterr().out)
    assert_updated(result, {
        "subagent_type": "bakeoff-worker", "description": "A task description",
        "prompt": "Do the task",
    })
    assert json.loads(result.stdout)["hookSpecificOutput"]["permissionDecisionReason"] == (
        "bakeoff-worker started with no model given; the effort 'low' was dropped, "
        "as a bake-off may set only medium, high or xhigh"
    )
    assert rows == [{
        "t": "fixed-time", "session": "session-123", "agent": "bakeoff-worker",
        "description": "A task description", "model": "no model given", "action": "kept",
        "effort": "low", "effort_action": "dropped",
    }]


def test_bakeoff_dropped_effort_with_model_reason(effort_guard, monkeypatch, capsys):
    rows = []
    monkeypatch.setattr(effort_guard, "append_row", rows.append)
    data = payload("bakeoff-worker", model="fable", effort="low")
    effort_guard.start_bakeoff(data["tool_input"], data["session_id"], "fixed-time")
    result = SimpleNamespace(returncode=0, stdout=capsys.readouterr().out)
    assert_updated(result, {
        "subagent_type": "bakeoff-worker", "description": "A task description",
        "prompt": "Do the task", "model": "fable",
    })
    assert json.loads(result.stdout)["hookSpecificOutput"]["permissionDecisionReason"] == (
        "bakeoff-worker started with model 'fable'; the effort 'low' was dropped, "
        "as a bake-off may set only medium, high or xhigh"
    )
    assert rows == [{
        "t": "fixed-time", "session": "session-123", "agent": "bakeoff-worker",
        "description": "A task description", "model": "fable", "action": "kept",
        "effort": "low", "effort_action": "dropped",
    }]


def test_bakeoff_empty_effort_passes_unchanged(tmp_path):
    result = run_hook(tmp_path, payload("bakeoff-worker", model="fable", effort=""))
    assert result.returncode == 0
    assert result.stdout == ""
    assert_kept_row(tmp_path / "ct" / LOG_SUFFIX, "fable", "no effort given", "none")


def test_bakeoff_model_without_effort_passes_unchanged(tmp_path):
    result = run_hook(tmp_path, payload("bakeoff-worker", model="fable"))
    assert result.returncode == 0
    assert result.stdout == ""
    assert_kept_row(tmp_path / "ct" / LOG_SUFFIX, "fable", "no effort given", "none")


def test_bakeoff_without_model_or_effort_is_logged(tmp_path):
    result = run_hook(tmp_path, payload("bakeoff-worker"))
    assert result.returncode == 0
    assert result.stdout == ""
    assert_kept_row(tmp_path / "ct" / LOG_SUFFIX, "no model given", "no effort given", "none")


def test_bakeoff_effort_only_is_kept_without_adding_model(tmp_path):
    result = run_hook(tmp_path, payload("bakeoff-worker", effort="high"))
    assert result.returncode == 0
    assert result.stdout == ""
    assert_kept_row(tmp_path / "ct" / LOG_SUFFIX, "no model given", "high", "kept")


@pytest.mark.parametrize("effort", ["medium", "high", "xhigh"])
def test_other_agent_drops_model_and_effort(tmp_path, effort):
    result = run_hook(tmp_path, payload("port-coder-1", model="fable", effort=effort))
    assert_updated(result, {
        "subagent_type": "port-coder-1", "description": "A task description",
        "prompt": "Do the task",
    })
    rows = dropped_row(tmp_path)
    assert len(rows) == 1
    assert rows[0]["agent"] == "port-coder-1"
    assert rows[0]["set"] == {"model": "fable", "effort": effort}
    assert rows[0]["action"] == "dropped"


@pytest.mark.parametrize("agent", ["x:bakeoff-worker", "bakeoff-worker-2", "Bakeoff-Worker"])
def test_lookalike_agent_drops_model_and_effort(tmp_path, agent):
    result = run_hook(tmp_path, payload(agent, model="fable", effort="high"))
    assert_updated(result, {
        "subagent_type": agent, "description": "A task description", "prompt": "Do the task",
    })
    rows = dropped_row(tmp_path)
    assert len(rows) == 1
    assert rows[0]["agent"] == agent
    assert rows[0]["set"] == {"model": "fable", "effort": "high"}
    assert rows[0]["action"] == "dropped"


def test_other_agent_without_fields_is_silent(tmp_path):
    result = run_hook(tmp_path, payload("port-coder-1"))
    assert result.returncode == 0
    assert result.stdout == ""
    assert not read_rows(tmp_path / "ct" / LOG_SUFFIX)
    assert not read_rows(legacy_log(tmp_path))


def test_log_uses_codeteam_home_and_creates_folders(tmp_path):
    result = run_hook(tmp_path, payload("bakeoff-worker", model="fable"))
    assert result.returncode == 0
    assert_kept_row(tmp_path / "ct" / LOG_SUFFIX, "fable", "no effort given", "none")
    assert not list((tmp_path / "home").rglob("agent-effort-guard.log"))


def test_unset_codeteam_home_logs_in_hook_repo(tmp_path):
    copied_hooks = tmp_path / "repo" / "share" / "claude-hooks"
    shutil.copytree(HOOK.parent, copied_hooks)
    result = run_hook(
        tmp_path, payload("bakeoff-worker", model="fable"),
        hook=copied_hooks / HOOK.name, codeteam_home=False,
    )
    assert result.returncode == 0
    assert_kept_row(tmp_path / "repo" / LOG_SUFFIX, "fable", "no effort given", "none")
    assert not list((tmp_path / "home").rglob("agent-effort-guard.log"))


def test_non_agent_tool_is_silent(tmp_path):
    data = payload("bakeoff-worker", model="fable")
    data["tool_name"] = "Bash"
    result = run_hook(tmp_path, data)
    assert result.returncode == 0
    assert result.stdout == ""
    assert not read_rows(tmp_path / "ct" / LOG_SUFFIX)
    assert not read_rows(legacy_log(tmp_path))


def test_bad_json_is_silent(tmp_path):
    result = run_hook(tmp_path, "{not json", raw=True)
    assert result.returncode == 0
    assert result.stdout == ""
    assert not read_rows(tmp_path / "ct" / LOG_SUFFIX)
    assert not read_rows(legacy_log(tmp_path))


def test_bakeoff_empty_model_is_logged_as_missing(tmp_path):
    result = run_hook(tmp_path, payload("bakeoff-worker", model=""))
    assert result.returncode == 0
    assert result.stdout == ""
    assert_kept_row(tmp_path / "ct" / LOG_SUFFIX, "no model given", "no effort given", "none")


def test_task_tool_also_keeps_bakeoff_model_and_effort(tmp_path):
    data = payload("bakeoff-worker", model="fable", effort="high")
    data["tool_name"] = "Task"
    result = run_hook(tmp_path, data)
    assert result.returncode == 0
    assert result.stdout == ""
    assert_kept_row(tmp_path / "ct" / LOG_SUFFIX, "fable", "high", "kept")
