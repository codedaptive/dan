# codechi:test zut
from dan.paths.env_name import env_name
from dan.testing.hooks import INHERITED_PREFIXES
import json
import os
from pathlib import Path

import pytest


HOOKS = Path(__file__).resolve().parents[3] / "share/claude-hooks"


@pytest.fixture(scope="module")
def scratch_team(tmp_path_factory):
    base = tmp_path_factory.mktemp("hook-wiring").resolve()
    home = base / "home"
    team = home / "devlop/team-example"
    repo = team / "workcrews/Widget/repo"
    inside = repo / "packages/Widget"
    inside.mkdir(parents=True)
    (repo / "outside").mkdir()
    (team / "team").mkdir()
    (team / "team/team.json").write_text(json.dumps({"lanes": {"Widget": {"path": "packages/Widget"}}}))
    manifest = team / "team.toml"
    manifest.write_text('orchestrator_owns = ["outside"]\n')
    env = {key: value for key, value in os.environ.items()
           if not key.startswith((*INHERITED_PREFIXES, "CT_", "GIT_", "PYTHON", "HERDR_"))}
    zone_env = dict(env, HOME=str(home), **{env_name('CODETEAM_HOME'): str(home / "devlop/codeteam")},
                    **{env_name('CODETEAM_MANIFEST'): str(manifest)}, **{env_name('CODETEAM_SESSION'): "Widget"},
                    **{env_name('CODETEAM_ZONE'): "packages/Widget"}, **{env_name('CODETEAM_SWT'): str(repo)})
    harness_home, outside, worktree = (base / name for name in ("R", "O", "W"))
    for path in (harness_home, outside, worktree):
        path.mkdir()
    harness_manifest = base / "moot.toml"
    harness_manifest.write_text(f'product = "moot"\nworktree_root = "{worktree}"\n')
    harness_env = dict(env, HOME=str(home), **{env_name('CODETEAM_MANIFEST'): str(harness_manifest)},
                       **{env_name('CODETEAM_HOME'): str(harness_home)})
    review_repo = home / "agent-review-record"
    (review_repo / ".git").mkdir(parents=True)
    review_env = dict(env, HOME=str(home), **{env_name('CODETEAM_SESSION'): "hooks"})
    review_guard = review_repo / ".git/codeteam-test-guards.json"
    review_guard.write_bytes(b"{not json")
    return {"repo": repo, "inside": inside, "outside": outside, "harness_home": harness_home,
            "zone_env": zone_env, "harness_env": harness_env, "review_repo": review_repo,
            "review_env": review_env, "review_guard": review_guard}


@pytest.mark.parametrize("script,args,tool,target,expected", [
    pytest.param("zone-guard.py", ("pretool",), "Edit", "zone-outside", "zone-deny",
                 id="zone-outside"),
    pytest.param("zone-guard.py", ("pretool",), "Edit", "env-keyed", "empty",
                 id="env-keyed"),
    pytest.param("zone-guard.py", ("pretool",), "Bash", "fresh-state", "empty",
                 id="fresh-state"),
    pytest.param("zone-guard.py", ("pretool",), "Edit", "inside", "empty",
                 id="zone-inside"),
    pytest.param("zone-guard.py", ("pretool",), None, None, "invalid-json",
                 id="zone-invalid-json"),
    pytest.param("harness-guard.py", (), "Write", "harness_home", "harness-deny",
                 id="harness-inside"),
    pytest.param("harness-guard.py", (), "Write", "outside", "empty",
                 id="harness-outside"),
    pytest.param("zone-guard.py", ("pretool",), "Edit", "process-cwd", "zone-deny",
                 id="process-cwd"),
    pytest.param("review-record.py", (), "Agent", "damaged-guard", "review-not-recorded",
                 id="review-damaged-guard"),
])
def test_run_hook_matches_subprocess(run_hook, scratch_team, monkeypatch, script, args, tool, target, expected):
    tree = scratch_team
    is_zone = script == "zone-guard.py"
    env = dict(tree["zone_env" if is_zone else "review_env" if script == "review-record.py" else "harness_env"])
    payload_cwd = tree["repo" if is_zone else "outside"]
    if target == "fresh-state":
        team = tree["repo"].parents[2]
        payload_cwd = team / "wo/zone/request-one"
        payload_cwd.mkdir(parents=True)
        env.update(**{env_name('CODETEAM_SWT'): str(team / "workcrews/zone/swt")}, **{env_name('CODETEAM_SESSION'): "zone"},
                   **{env_name('CODETEAM_ZONE'): "zone"}, **{env_name('CODETEAM_OWNS'): "zone"})
        (payload_cwd / ".git").mkdir()
        payload = {"tool_name": "Bash", "tool_input": {"command": "git config alias.zz update-ref"},
                   "cwd": str(payload_cwd)}
        first = run_hook(HOOKS / script, args, input=json.dumps(payload), env=env)
        assert (first.returncode, first.stdout, first.stderr) == (0, "", "")
        payload["tool_input"]["command"] = "git zz refs/heads/zone/x HEAD"
        data = json.dumps(payload)
    elif target == "process-cwd":
        first = run_hook(HOOKS / script, args, input="{}", env=env)
        assert (first.returncode, first.stdout, first.stderr) == (0, "", "")
        payload_cwd = tree["repo"]
        data = json.dumps({"tool_name": tool, "tool_input": {"file_path": "outside/file"}})
    elif target == "damaged-guard":
        data = json.dumps({
            "hook_event_name": "PostToolUse", "tool_name": tool,
            "tool_input": {"subagent_type": "change-reviewer", "prompt": "Unit: review-unit"},
            "tool_response": "FAIL\n\nshare/x.py:12 Secret is exposed.\nReason: code-wrong\nKind: security\nSeverity: 1",
            "cwd": str(tree["review_repo"]),
        })
    else:
        if target in ("zone-outside", "env-keyed"):
            target_path = tree["repo"] / "outside" / "file"
        elif target is not None:
            target_path = tree[target] / "file"
        data = "not json" if tool is None else json.dumps({
            "tool_name": tool, "tool_input": {"file_path": str(target_path)}, "cwd": str(payload_cwd),
        })
        if target == "env-keyed":
            first = run_hook(HOOKS / script, args, input=data, env=env)
            assert first.returncode == 2
            env[env_name('CODETEAM_SESSION')] = ""
    result = run_hook(HOOKS / script, args, input=data, env=env, cwd=payload_cwd)
    if target == "damaged-guard":
        assert result.files.read_bytes(tree["review_guard"]) == b"{not json"
    if target in ("fresh-state", "env-keyed", "process-cwd"):
        assert first.ctx.state is not result.ctx.state
        assert first.ctx.ports.files is not result.files
    reference = json.loads(Path(__file__).with_name("hook_wiring.json").read_text())[target or "invalid"]
    base = str(Path(env["HOME"]).parent)
    assert [result.returncode, result.stdout, result.stderr] == [
        reference[0], reference[1].replace("{base}", base), reference[2].replace("{base}", base)]
    if expected == "zone-deny":
        assert result.returncode == 2
        assert result.stderr.startswith("Zone guard")
        if target == "process-cwd":
            assert str(tree["repo"] / "outside" / "file") in result.stderr
    elif expected == "harness-deny":
        assert result.returncode == 0
        assert json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"
    elif expected == "review-not-recorded":
        assert result.returncode == 0
        assert "review not recorded" in json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]
    else:
        assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
