# codechi:test zit
"""Exercise hook launchers directly so their interpreter choice is part of the contract."""
from dan.paths.env_name import env_name
import json
from pathlib import Path
import shutil
import subprocess

import pytest

from dan.testing.program_tools import calls, tool_environment

ROOT = Path(__file__).resolve().parents[3]
pytestmark = pytest.mark.program
HOOKS = ROOT / "share/claude-hooks"


@pytest.fixture
def checkout(tmp_path):
    env = dict(HOME=str(tmp_path), **tool_environment(tmp_path), **{env_name('CODETEAM_MANIFEST'): ""},
               GIT_CONFIG_NOSYSTEM="1", GIT_ALLOW_PROTOCOL="file", PYTHONNOUSERSITE="1")
    repo = tmp_path / "sample repo"
    repo.mkdir()
    (repo / "tracked").write_text("base")
    (repo / ".git").mkdir()
    return repo, env


def run_entry(script, folder, env, event):
    result = subprocess.run([script], cwd=folder, env=env, input=json.dumps(event), text=True,
                            capture_output=True, timeout=15)
    assert (result.returncode, result.stderr) == (0, "")
    return result.stdout


def test_worktree_entries(checkout):
    repo, env = checkout
    dest = repo / ".claude/worktrees/child"
    assert run_entry(HOOKS / "worktree-create.py", repo, env, {"name": "child"}) == f"{dest}\n"
    assert (dest / "tracked").read_text() == "base"
    assert run_entry(HOOKS / "worktree-remove.py", repo, env, {"worktree_path": str(dest)}) == ""
    assert any("add" in args for args in calls(repo.parent, "git"))
    assert not dest.exists()
    assert not (repo / ".git/worktree-hook/child").exists()


def test_metrics_entry(tmp_path, checkout):
    repo, env = checkout
    env["CLAUDE_METRICS_DIR"] = str(tmp_path)
    event = {"model": {"display_name": "Sample"}, "context_window": {"total_input_tokens": 2000}}
    assert run_entry(HOOKS / "capture-metrics.sh", repo, env, event) == "[Sample] 2k tok  $0.00\n"
    assert json.loads((tmp_path / "sample repo.jsonl").read_text())["raw"] == event


@pytest.mark.parametrize("broken", [False, True], ids=["python", "missing-package"])
@pytest.mark.parametrize("command,mode,outcome", [
    ('git -C "~/sample repo" push', "block", "block"),
    ("cd 'sample repo' && git push", "warn", "warn"),
    ("git push", "block", "allow"),
    ("git -C absent push", "block", "passthrough"),
])
def test_push_entry(tmp_path, checkout, broken, command, mode, outcome):
    repo, env = checkout
    script = HOOKS / "gate-push.sh"
    if broken:
        # A standalone copy has no sibling lib/dan. Its import must fail.
        copy = tmp_path / "copy/share/claude-hooks"
        copy.mkdir(parents=True)
        script = shutil.copy(script, copy)
    # Verify which Python actually ran and whether the package loaded, even on fallback.
    (tmp_path / "sitecustomize.py").write_text(
        "import atexit, sys, pathlib\n"
        "@atexit.register\n"
        "def observe():\n"
        "    pathlib.Path(__file__).with_name('imports').write_text("
        "sys.executable + ' ' + str('dan.hooks.gate_push' in sys.modules))\n")
    env.update(CLAUDE_HOOK_MODE=mode, PYTHONPATH=str(tmp_path))
    if outcome in ("block", "warn"):
        (repo / "tracked").write_text("dirty")
    cwd = repo if command == "git push" else tmp_path
    stdout = run_entry(script, cwd, env, {"tool_input": {"command": command}})
    assert (tmp_path / "imports").read_text() == f"/opt/homebrew/bin/python3 {not broken}"
    audit, = (tmp_path / ".claude/audit/hook-events.log").read_text().splitlines()
    details = "reason=target_unknown | dir=absent" if outcome == "passthrough" else f"repo={repo} | branch=main"
    if outcome in ("block", "warn"):
        details += " | violations=uncommitted_files; "
    assert audit.endswith(f" | gate-push | mode={mode} | result={outcome} | {details}")
    if outcome == "block":
        decision = json.loads(stdout)
        assert decision["permissionDecision"] == "deny"
        assert f"git push to {repo} (branch main) blocked. Violations: uncommitted_files; " in decision["reason"]
    else:
        assert stdout == ""


def test_broken_zone_import_is_silent(tmp_path, checkout):
    repo, env = checkout
    (tmp_path / "sitecustomize.py").write_text(
        "import sys\nsys.modules['dan.zone.record_review'] = None\n")
    env.update(PYTHONPATH=str(tmp_path))
    event = {"tool_input": {"subagent_type": "change-reviewer", "prompt": "Unit: sample"}, "tool_response": "PASS"}
    assert run_entry(HOOKS / "review-record.py", repo, env, event) == ""
    assert not (repo / ".git/codeteam-test-guards.json").exists()


@pytest.mark.parametrize("home", ["set", "unset", "empty"])
def test_broken_zone_guard_import_is_logged(tmp_path, checkout, home):
    repo, env = checkout
    fallback_home = tmp_path / "fallback-home"
    fallback_home.mkdir()
    (tmp_path / "sitecustomize.py").write_text(
        "import pwd, sys\nfrom types import SimpleNamespace\n"
        f"pwd.getpwuid = lambda uid: SimpleNamespace(pw_dir={str(fallback_home)!r})\n"
        "sys.modules['dan.paths.env_name'] = None\n")
    env.update(PYTHONPATH=str(tmp_path), **{env_name('CODETEAM_SESSION'): "Widget", env_name('CODETEAM_ZONE'): "hooks"})
    if home == "unset":
        env.pop("HOME")
    elif home == "empty":
        env["HOME"] = ""
    assert run_entry(HOOKS / "zone-guard.py", repo, env, {"tool_name": "Bash", "tool_input": {"command": "true"}}) == ""
    if home == "empty":
        assert not list(tmp_path.rglob("hook-events.log"))
        return
    log = (tmp_path if home == "set" else fallback_home) / ".claude/audit/hook-events.log"
    assert log.exists()
    lines = log.read_text().splitlines()
    assert len(lines) == 1
    prefix = " | zone-guard | lane=Widget | zone=hooks | result=error_fail_open | "
    assert prefix in lines[0]
    assert "ModuleNotFoundError: import of dan.paths.env_name halted" in lines[0].split(prefix, 1)[1]
