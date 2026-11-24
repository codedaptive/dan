import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[3]
HOOK = ROOT / "share/claude-hooks/review-record.py"


@pytest.mark.parametrize(
    "reviewer, tool, response, damaged",
    [
        pytest.param(
            "change-reviewer", "Agent",
            "FAIL\n\nshare/x.py:12 Secret is exposed.\nReason: code-wrong\nKind: security\nSeverity: 1",
            False, id="change-reviewer-fail",
        ),
        pytest.param(
            "spec-guard-check", "Task",
            {"content": [{"type": "text", "text":
                "FINDINGS\n\nFinding 1. `share/x.py:12`, severity 1, `Reason: code-wrong`, Kind: security.\n"
                "The token is logged.\n\nChecks: interface ok"}]},
            False, id="spec-guard-findings",
        ),
        pytest.param(
            "change-reviewer", "Agent",
            "FAIL\n\nshare/x.py:12 Secret is exposed.\nReason: code-wrong\nKind: security\nSeverity: 1",
            True, id="damaged-guard",
        ),
    ],
)
def test_review_record(tmp_path, monkeypatch, reviewer, tool, response, damaged):
    for key in os.environ:
        if key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON")):
            monkeypatch.delenv(key)
    env = dict(os.environ, CODETEAM_SESSION="hooks")
    folder = tmp_path / "agent-review-record"
    subprocess.run(["git", "init", str(folder)], check=True, capture_output=True, env=env)
    git_dir = subprocess.check_output(
        ["git", "-C", str(folder), "rev-parse", "--absolute-git-dir"], text=True, env=env
    ).strip()
    guard = Path(git_dir) / "codeteam-test-guards.json"
    if damaged:
        guard.write_bytes(b"{not json")
    payload = {
        "hook_event_name": "PostToolUse",
        "tool_name": tool,
        "tool_input": {"subagent_type": reviewer, "prompt": "Unit: review-unit"},
        "tool_response": response,
        "cwd": str(folder),
    }
    result = subprocess.run(
        [sys.executable, str(HOOK)], input=json.dumps(payload), text=True,
        capture_output=True, env=env, check=False,
    )
    if damaged:
        assert guard.read_bytes() == b"{not json"
        assert result.returncode == 0
        return

    loader = importlib.machinery.SourceFileLoader("zone_tool", str(ROOT / "bin/zone-tool"))
    spec = importlib.util.spec_from_loader("zone_tool", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    findings = module.review_findings(folder)
    assert len(findings) == 1
    assert {key: findings[0][key] for key in ("where", "kind", "severity", "reason", "owner", "wo")} == {
        "where": "share/x.py:12", "kind": "security", "severity": 1,
        "reason": "code-wrong", "owner": "hooks", "wo": "agent-review-record",
    }
    if reviewer == "change-reviewer":
        assert findings[0]["text"] == "share/x.py:12 Secret is exposed."
        reviews = json.loads(guard.read_text())["reviews"]
        assert len(reviews) == 1
        assert reviews[0]["verdict"] == "FAIL"
        assert reviews[0]["security"] is True
        assert reviews[0]["unit"] == "review-unit"
    else:
        assert "The token is logged." in findings[0]["text"]
        assert "Kind:" not in findings[0]["text"]
        assert "Severity" not in findings[0]["text"]
    assert result.returncode == 0
