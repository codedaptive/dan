"""agent-effort-guard cases that run the real hook.

Each case runs the real share/claude-hooks/agent-effort-guard.py (one case a
copy of it) as a subprocess with JSON on stdin (malformed text in the
bad-JSON case); most write a real log file, the silent cases
check that none is written. Each case starts the hook as a separate program,
not in process: a drive of an operational feature, so these are validation tests
(R-29 item 3), not integration tests, which call the code in process (R-29 item 5). The direct-handler tests stay in
zone/tests/test_agent_effort_guard.py; the shared helpers (HOOK, payload,
assert_updated) are loaded from it.
"""

import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "validation",
    reason="validation group only; run with CODETEAM_TEST_GROUP=validation",
)

_UNIT_PATH = Path(__file__).resolve().parents[1] / "test_agent_effort_guard.py"
_spec = importlib.util.spec_from_file_location("agent_effort_guard_unit_helpers", _UNIT_PATH)
_unit = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_unit)
HOOK, payload, assert_updated = _unit.HOOK, _unit.payload, _unit.assert_updated
LOG_SUFFIX = Path("scratchpad/usage/agent-effort-guard.log")
# 300 s: the hook reads one JSON payload and appends at most one log line, well under a second, so the bound leaves
# a busy machine hundreds of times that; it is there to end a hook that never returns.
HOOK_BOUND = 300


def run_hook(tmp_path, payload, *, hook=HOOK, codeteam_home=True, raw=False):
    env = os.environ.copy()
    env["HOME"] = str(tmp_path / "home")
    if codeteam_home:
        env["CODETEAM_HOME"] = str(tmp_path / "ct")
    else:
        env.pop("CODETEAM_HOME", None)
    args = [sys.executable, str(hook)]
    try:
        return subprocess.run(
            args,
            input=payload if raw else json.dumps(payload),
            capture_output=True,
            text=True,
            env=env,
            timeout=HOOK_BOUND,
        )
    except subprocess.TimeoutExpired:
        pytest.fail(f"{args!r} did not return within {HOOK_BOUND} s")


def read_rows(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines()]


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
