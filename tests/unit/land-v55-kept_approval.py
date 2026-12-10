from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import importlib
import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_kept_approval", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})

RECORDED_FIX = (
    "diff --git a/app.py b/app.py\n"
    "index 1234567..89abcde 100644\n"
    "--- a/app.py\n"
    "+++ b/app.py\n"
    "@@ -10,3 +10,4 @@ def greet(name):\n"
    "     message = f'Hello, {name}'\n"
    "+    print(message)\n"
    "     return message\n"
    " \n"
)


@pytest.fixture
def state(monkeypatch):
    team = SimpleNamespace(repo=Path("repo"))
    jj = SimpleNamespace(unchanged_since=Mock(return_value=False), fix_diff=Mock(return_value="fix\n"))
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "approval_record", Mock(return_value={"reviewed": "R", "fix": "fix\n"}), raising=False)
    return team, jj


@pytest.mark.parametrize("fix, diff, expected", [
    pytest.param("fix\n", "fix\n", ("re-record-fix", "A"), id="fix-match"),
    pytest.param("fix\n", "fix\nextra\n", None, id="fix-differs"),
    pytest.param(
        RECORDED_FIX,
        RECORDED_FIX.replace("1234567..89abcde", "abcdef0..1234567").replace(
            "@@ -10,3 +10,4 @@", "@@ -20,3 +20,4 @@"
        ),
        ("re-record-fix", "A"), id="shifted",
    ),
    pytest.param(
        RECORDED_FIX, RECORDED_FIX.replace("@@ -10,3 +10,4 @@ def greet(name):", "@@ -20,3 +20,4 @@ def hello(name):"),
        None, id="section-changed",
    ),
    pytest.param(RECORDED_FIX, RECORDED_FIX.replace("return message", "return name"), None, id="context-changed"),
    pytest.param(RECORDED_FIX, RECORDED_FIX.replace("+    print(message)", "+    print(name)"), None, id="changed-line"),
    pytest.param(
        RECORDED_FIX,
        RECORDED_FIX + "diff --git a/other.py b/other.py\nindex 1111111..2222222 100644\n"
        "--- a/other.py\n+++ b/other.py\n@@ -1 +1,2 @@\n value = 1\n+print(value)\n",
        None, id="extra-file",
    ),
])
def test_kept_approval_fix(state, fix, diff, expected):
    team, jj = state
    cl.approval_record.return_value = {"reviewed": "R", "fix": fix}
    jj.fix_diff.return_value = diff
    assert cl.kept_approval(team, "app", "A", "C") == expected
    jj.fix_diff.assert_called_once_with(team.repo, "A", "C")


@pytest.mark.parametrize("record", [None, {"reviewed": "R"}, {"reviewed": "R", "fix": ""}, {"reviewed": "R", "fix": 5}])
def test_missing_or_invalid_fix_record_cannot_keep(state, record):
    team, jj = state
    cl.approval_record.return_value = record
    assert cl.kept_approval(team, "app", "A", "C") is None
    jj.unchanged_since.assert_called_once_with(team.repo, "C", "A")
    cl.approval_record.assert_called_once_with(team, "app", "A")


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
