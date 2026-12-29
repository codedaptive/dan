# codechi:test zit
import json
from pathlib import Path

import pytest

from dan.hooks.provenance.main import main
from dan.hooks.session import Session
from dan.paths.env_name import env_name
from dan.testing.hooks import hook_inputs


@pytest.mark.parametrize("session,headers,refused", [
    pytest.param("lane", ["*** Add File: crates/other/file"], "crates/other/file", id="outside"),
    pytest.param("lane", ["*** Add File: crates/cli/inside"], None, id="inside"),
    pytest.param("lane", ["*** Add File: crates/cli/inside", "*** Delete File: crates/other/file"], "crates/other/file",
                 id="mixed"),
    pytest.param("lane", ["  *** Add File: crates/cli/inside  "], None, id="indented-add-inside"),
    pytest.param("lane", ["  *** Add File: crates/other/file  "], "crates/other/file", id="indented-add-outside"),
    pytest.param("lane", ["  *** Update File: crates/cli/inside  "], None, id="indented-update-inside"),
    pytest.param("lane", ["  *** Update File: crates/other/file  "], "crates/other/file", id="indented-update-outside"),
    pytest.param("lane", ["  *** Delete File: crates/cli/inside  "], None, id="indented-delete-inside"),
    pytest.param("lane", ["  *** Delete File: crates/other/file  "], "crates/other/file", id="indented-delete-outside"),
    pytest.param("lane", ["*** Update File: crates/cli/source", "  *** Move to: crates/cli/inside  "], None,
                 id="indented-move-inside"),
    pytest.param("lane", ["*** Update File: crates/cli/source", "  *** Move to: crates/other/file  "], "crates/other/file",
                 id="indented-move-outside"),
    pytest.param("staff", ["*** Update File: docs/design/x.md"], "docs/design/x.md", id="packages-workshop"),
    pytest.param("staff", ["*** Add File: notes/ok.md"], None, id="packages-allowed"),
])
def test_zone_guard_codex_patch(run_hook, team_env, tmp_path, session, headers, refused):
    repo, env = team_env(tmp_path, session)
    manifest = Path(env[env_name("CODETEAM_MANIFEST")])
    manifest.write_text('workshop_files = ["docs/design/"]\n' + manifest.read_text())
    fixture = Path(__file__).resolve().parents[3] / "zone/tests/hook_cases/codex/pre-tool-use-apply-patch.json"
    payload = json.loads(fixture.read_text())
    payload["cwd"] = str(repo)
    payload["tool_input"]["command"] = "\n".join(["*** Begin Patch", *headers, "*** End Patch"])
    result = run_hook(Path("zone-guard.py"), ("pretool",), input=json.dumps(payload), env=env, cwd=repo)
    if refused:
        assert result.returncode == 2
        assert result.stderr.startswith("Zone guard:")
        assert "apply_patch of" in result.stderr
        assert refused in result.stderr
    else:
        assert (result.returncode, result.stdout, result.stderr) == (0, "", "")


@pytest.mark.parametrize("target,denied", [
    pytest.param("harness", True, id="harness"),
    pytest.param("outside", False, id="outside"),
])
def test_harness_guard_codex_patch(run_hook, tmp_path, target, denied):
    base = tmp_path.resolve()
    home, harness, outside, worktree = (base / name for name in ("home", "R", "O", "W"))
    for folder in (home, harness, outside, worktree):
        folder.mkdir()
    manifest = base / "moot.toml"
    manifest.write_text(f'product = "moot"\nworktree_root = "{worktree}"\n')
    env = {"HOME": str(home), env_name("CODETEAM_MANIFEST"): str(manifest),
           env_name("CODETEAM_HOME"): str(harness)}
    path = (harness if target == "harness" else outside) / "file"
    fixture = Path(__file__).resolve().parents[3] / "zone/tests/hook_cases/codex/pre-tool-use-apply-patch.json"
    payload = json.loads(fixture.read_text())
    payload["cwd"] = str(outside)
    payload["tool_input"]["command"] = f"*** Begin Patch\n*** Add File: {path}\n+new\n*** End Patch"
    result = run_hook(Path("harness-guard.py"), input=json.dumps(payload), env=env, cwd=outside)
    assert result.returncode == 0
    if denied:
        assert result.stdout
        decision = json.loads(result.stdout)["hookSpecificOutput"]
        assert decision["permissionDecision"] == "deny"
        assert f"apply_patch of `{path}`" in decision["permissionDecisionReason"]
    else:
        assert result.stdout == ""


def test_provenance_codex_patch(tmp_path):
    repo = tmp_path.resolve() / "repo"
    cwd = repo / "sub"
    fixture = Path(__file__).resolve().parents[3] / "zone/tests/hook_cases/codex/post-tool-use-apply-patch.json"
    payload = json.loads(fixture.read_text())
    payload["cwd"] = str(cwd)
    payload["tool_input"]["command"] = "*** Begin Patch\n*** Update File: first.txt\n*** Move to: second.txt\n*** End Patch"
    ctx = Session(**hook_inputs({}, json.dumps(payload), cwd=str(cwd)))
    ctx.ports.files.ensure_folder(cwd)
    ctx.ports.files.ensure_folder(repo / ".git")
    ctx.ports.git.init(str(repo))
    assert main(ctx) == 0
    record = repo / ".git/codeteam-provenance.jsonl"
    assert ctx.ports.files.exists(record)
    assert [json.loads(line)["f"] for line in ctx.ports.files.read_text(record).splitlines()] == [
        "sub/first.txt", "sub/second.txt"]
