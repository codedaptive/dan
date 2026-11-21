import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[3] / "share/claude-hooks/done-list-count.py"
NO_LIST = "NO DONE LIST: this order names no done items"


@pytest.fixture
def hook(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    root = tmp_path / "worktree"
    root.mkdir()
    manifest = tmp_path / "sample.toml"
    manifest.write_text(f"worktree_root = {json.dumps(str(root))}\n")
    env = os.environ.copy()
    for name in ("CODETEAM_MANIFEST", "CODETEAM_ZONE", "CODETEAM_SESSION"):
        env.pop(name, None)
    env.update(HOME=str(home), CODETEAM_MANIFEST=str(manifest))

    def run(payload, *, changes=None, raw=False):
        run_env = env.copy()
        for name, value in (changes or {}).items():
            if value is None:
                run_env.pop(name, None)
            else:
                run_env[name] = str(value)
        result = subprocess.run(
            [sys.executable, str(SCRIPT)],
            input=payload if raw else json.dumps(payload),
            text=True, capture_output=True, env=run_env, cwd=tmp_path,
        )
        assert result.returncode == 0, result.stderr
        if result.stdout:
            output = json.loads(result.stdout)
            assert "permissionDecision" not in output
            assert "permissionDecision" not in output.get("hookSpecificOutput", {})
            assert output.get("decision") != "deny"
            assert output.get("continue") is not False
        return result.stdout

    return run, root, tmp_path


def payload(prompt, tool="Agent", subagent="request-lead", cwd=None):
    result = {"tool_name": tool, "tool_input": {"subagent_type": subagent, "prompt": prompt}}
    if cwd is not None:
        result["cwd"] = str(cwd)
    return result


def assert_line(stdout, line):
    assert json.loads(stdout) == {
        "systemMessage": line,
        "hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": line},
    }


def rows(root):
    return [json.loads(line) for line in (root / "land/done-lists.jsonl").read_text().splitlines()]


def test_request_lead_reports_and_records_done_count(hook):
    run, root, _ = hook
    (root / "land").mkdir()
    out = run(payload("# Example order\n## Done\n- first\n- second\n"),
              changes={"CODETEAM_ZONE": "cli", "CODETEAM_SESSION": "other"})
    assert_line(out, "done items: 2")
    record, = rows(root)
    assert set(record) == {"t", "zone", "heading", "n"}
    assert isinstance(record["t"], str)
    datetime.fromisoformat(record["t"].replace("Z", "+00:00"))
    assert record["zone"] == "cli"
    assert record["heading"] == "Example order"
    assert record["n"] == 2


def test_no_done_list_reports_and_records_zero(hook):
    run, root, _ = hook
    (root / "land").mkdir()
    assert_line(run(payload("  Plain brief\nno list here")), NO_LIST)
    record, = rows(root)
    assert record["n"] == 0
    assert record["zone"] is None
    assert record["heading"] == "Plain brief"


def test_relative_order_uses_payload_cwd_and_order_heading(hook):
    run, root, tmp = hook
    (root / "land").mkdir()
    order = tmp / "workspace/ledger/orders/a.md"
    order.parent.mkdir(parents=True)
    order.write_text("# Actual order\n## Done when\n- one\n- two\n- three\n")
    out = run(payload("Read `ledger/orders/a.md`.", cwd=tmp / "workspace"))
    assert_line(out, "done items: 3")
    record, = rows(root)
    assert record["heading"] == "Actual order"
    assert record["n"] == 3


def test_missing_land_directory_is_not_created(hook):
    run, root, _ = hook
    assert_line(run(payload("## Done\n- one")), "done items: 1")
    assert not (root / "land").exists()


def test_unset_manifest_still_prints(hook):
    run, root, _ = hook
    (root / "land").mkdir()
    assert_line(run(payload("## Done\n- one"), changes={"CODETEAM_MANIFEST": None}), "done items: 1")
    assert not (root / "land/done-lists.jsonl").exists()


def test_unreadable_manifest_still_prints(hook):
    run, root, tmp = hook
    (root / "land").mkdir()
    assert_line(run(payload("## Done\n- one"), changes={"CODETEAM_MANIFEST": tmp / "missing.toml"}), "done items: 1")
    assert not (root / "land/done-lists.jsonl").exists()


def test_task_records_session_fallback_and_appends(hook):
    run, root, _ = hook
    (root / "land").mkdir()
    for prompt, line in [("# First\n## Done\n- one", "done items: 1"), ("# Second", NO_LIST)]:
        assert_line(run(payload(prompt, tool="Task"), changes={"CODETEAM_SESSION": "session-a"}), line)
    records = rows(root)
    assert [(row["heading"], row["n"], row["zone"]) for row in records] == [
        ("First", 1, "session-a"), ("Second", 0, "session-a")
    ]


def test_heading_is_limited_to_200_characters(hook):
    run, root, _ = hook
    (root / "land").mkdir()
    assert_line(run(payload("# " + "x" * 210 + "\n## Done\n- one")), "done items: 1")
    record, = rows(root)
    assert record["heading"] == "x" * 200


@pytest.mark.parametrize("request", [
    payload("## Done\n- one", subagent="other"),
    payload("## Done\n- one", tool="Bash"),
], ids=["other-subagent", "other-tool"])
def test_unrelated_calls_are_silent_and_unrecorded(hook, request):
    run, root, _ = hook
    (root / "land").mkdir()
    assert run(request) == ""
    assert not (root / "land/done-lists.jsonl").exists()


@pytest.mark.parametrize("request,raw", [
    ("not json", True),
    ({"tool_name": "Agent", "tool_input": []}, False),
    ({"tool_name": "Agent", "tool_input": {"subagent_type": "request-lead", "prompt": []}}, False),
], ids=["invalid-json", "list-tool-input", "non-string-prompt"])
def test_invalid_input_never_denies(hook, request, raw):
    run, root, _ = hook
    (root / "land").mkdir()
    out = run(request, raw=raw)
    assert "deny" not in out.lower()
    assert not (root / "land/done-lists.jsonl").exists()
