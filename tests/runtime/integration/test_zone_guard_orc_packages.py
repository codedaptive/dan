"""Guard writes under the coordinator contract for R-41 item 2.

The eleven orc_* git helpers and make_dir_refusal are the real ones; orc_pathspec, git_top and zone_guard_absorb are fakes
that fail any call. The git cases that reach the real orc_pathspec.py and git_top.py are in
tests/runtime/integration/test_zone_guard_orc_git.py.
"""
import importlib.util
import io
import json
import shutil
import sys
from pathlib import Path

import pytest


HOOKS = Path(__file__).resolve().parents[3] / "share/claude-hooks"
REASON = "FAKE-REASON `crates/cli` lane cli"


@pytest.fixture
def run_guard(tmp_path, monkeypatch, capsys):
    home = tmp_path / "home"
    repo = home / "devlop/team-product/wo/orc/request"
    (repo / "crates/cli/src").mkdir(parents=True)
    (repo / "docs").mkdir()
    (repo / ".git").mkdir()
    share = tmp_path / "share"
    hooks = share / "claude-hooks"
    hooks.mkdir(parents=True)
    shutil.copyfile(HOOKS / "zone-guard.py", hooks / "zone-guard.py")
    shutil.copyfile(HOOKS / "zone_guard_own_name.py", hooks / "zone_guard_own_name.py")
    ORC_HELPERS = ("orc_from_file.py", "orc_index_only.py", "orc_git_paths.py", "orc_stash_words.py",
                   "orc_rewrites_worktree.py", "orc_judge_pathspec.py", "orc_judge_top.py",
                   "orc_judge_from_file.py", "orc_git_stash.py", "orc_git_worktree.py", "orc_git_refusal.py",
                   "make_dir_refusal.py")
    for name in ORC_HELPERS:
        shutil.copyfile(HOOKS / name, hooks / name)
    (share / "lane_own_owns.py").write_text(
        "def lane_own_owns(*args, **kwargs):\n    raise AssertionError('unexpected lane_own_owns')\n"
    )
    (share / "lane_walls.py").write_text(
        "OWNED_DOC_DIRS = ()\n"
        "def load_walls(*args, **kwargs):\n    raise AssertionError('unexpected load_walls')\n"
        "def refused_by(*args, **kwargs):\n    raise AssertionError('unexpected refused_by')\n"
    )
    (hooks / "orc_pathspec.py").write_text(
        "def orc_pathspec(*args, **kwargs):\n    raise AssertionError('unexpected orc_pathspec')\n"
    )
    (hooks / "git_top.py").write_text(
        "def git_top(*args, **kwargs):\n    raise AssertionError('unexpected git_top')\n"
    )
    (hooks / "zone_guard_absorb.py").write_text(
        "def absorb_refusal(*args, **kwargs):\n    raise AssertionError('unexpected absorb_refusal')\n"
    )
    (hooks / "orc_package_refusal.py").write_text(
        "import json\nfrom pathlib import Path\n"
        "def orc_package_refusal(path, manifest, codeteam_home):\n"
        "    with (Path(__file__).parent / 'calls.jsonl').open('a') as f:\n"
        "        f.write(json.dumps([str(path), str(manifest), str(codeteam_home)]) + chr(10))\n"
        f"    if str(path) in ({str(repo.resolve())!r}, {str((repo / 'crates/cli').resolve())!r}) or '/crates/cli/' in str(path):\n"
        "        return 'FAKE-REASON `crates/cli` lane cli'\n"
        "    return None\n"
    )
    manifest = home / "devlop/team-product/team.toml"
    ct_home = home / "devlop/codeteam"
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("CODETEAM_HOME", str(ct_home))
    monkeypatch.setenv("CODETEAM_SESSION", "orc")
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    monkeypatch.delenv("CODETEAM_SWT", raising=False)
    monkeypatch.delenv("CODETEAM_ZONE", raising=False)
    # A copy of sys.path, restored after each test, drops the share/ the guard appends. share/ is not prepended:
    # the guard's own append must find lane_walls and lane_own_owns there.
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.syspath_prepend(str(hooks))
    for module in ("lane_walls", "lane_own_owns", "zone_guard_absorb", "orc_package_refusal", "git_top",
                   "orc_pathspec", "orc_from_file", "orc_index_only", "orc_git_paths", "orc_stash_words",
                   "orc_rewrites_worktree", "orc_judge_pathspec", "orc_judge_top", "orc_judge_from_file",
                   "orc_git_stash", "orc_git_worktree", "orc_git_refusal", "make_dir_refusal", "zone_guard_own_name"):
        monkeypatch.delitem(sys.modules, module, raising=False)

    def run(tool, tool_input, session="orc", with_manifest=True, cwd=None):
        monkeypatch.setenv("CODETEAM_SESSION", session)
        if with_manifest:
            monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
        else:
            monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
        spec = importlib.util.spec_from_file_location("guard_orc_test", hooks / "zone-guard.py")
        guard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(guard)
        payload = {"tool_name": tool, "tool_input": tool_input, "cwd": str(cwd or repo)}
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
        monkeypatch.setattr(sys, "argv", [str(hooks / "zone-guard.py"), "pretool"])
        code = 0
        try:
            guard.main()
        except SystemExit as exited:
            code = exited.code
        stderr = capsys.readouterr().err
        log = home / ".claude/audit/hook-events.log"
        assert not log.exists() or "error_fail_open" not in log.read_text()
        return code, stderr

    return run, repo, manifest, ct_home, hooks


def test_edit_package_is_refused_and_passes_arguments(run_guard):
    run, repo, manifest, ct_home, hooks = run_guard
    path = repo / "crates/cli/src/main.rs"
    code, stderr = run("Edit", {"file_path": str(path)})
    assert code == 2
    assert stderr.startswith("Zone guard:")
    assert REASON in stderr
    calls = [json.loads(line) for line in (hooks / "calls.jsonl").read_text().splitlines()]
    assert [str(path.resolve()), str(manifest), str(ct_home)] in calls


@pytest.mark.parametrize("tool,key", [("Write", "file_path"), ("MultiEdit", "file_path"), ("NotebookEdit", "notebook_path")])
def test_other_edit_tools_refuse_package(run_guard, tool, key):
    run, repo, _, _, _ = run_guard
    code, stderr = run(tool, {key: str(repo / "crates/cli/src/main.rs")})
    assert code == 2
    assert stderr.startswith("Zone guard:")
    assert REASON in stderr


def test_write_root_readme_allowed(run_guard):
    run, repo, _, _, _ = run_guard
    assert run("Write", {"file_path": str(repo / "README")}) == (0, "")


@pytest.mark.parametrize("command", [
    "echo x > crates/cli/src/new.rs",
    "sed -i '' s/a/b/ crates/cli/src/main.rs",
    "echo x | tee crates/cli/src/new.rs",
    "perl -i -pe s/a/b/ crates/cli/src/main.rs",
    "cp README crates/cli/src/new.rs",
    "mv README crates/cli/src/new.rs",
    "rm crates/cli/src/main.rs",
    "touch crates/cli/src/new.rs",
])
def test_shell_package_writes_refused(run_guard, command):
    run, _, _, _, _ = run_guard
    code, stderr = run("Bash", {"command": command})
    assert code == 2
    assert stderr.startswith("Zone guard:")
    assert REASON in stderr


def test_git_add_top_pathspec_is_allowed(run_guard):
    run, repo, _, _, _ = run_guard
    assert run("Bash", {"command": 'git add ":(top)"'}, cwd=repo / "docs") == (0, "")


def test_git_add_dot_is_allowed(run_guard):
    run, repo, _, _, _ = run_guard
    assert run("Bash", {"command": "git add ."}, cwd=repo) == (0, "")


@pytest.mark.parametrize("command", [
    "git add crates/cli/src/main.rs",
    "jj status",
    "make zone-test-one DIR=crates/cli",
    "cargo build",
    "swift build",
    "xcodebuild test",
    "python script.py",
])
def test_git_jj_and_build_commands_allowed(run_guard, command):
    run, _, _, _, _ = run_guard
    assert run("Bash", {"command": command}) == (0, "")


@pytest.mark.parametrize("command", [
    "git checkout -b feature",
    "git restore --staged crates/cli/src/main.rs",
    "git clean -n",
    "git clean --dry-run -d",
    "git reset --soft HEAD~1",
    "git reset HEAD crates/cli/src/main.rs",
    "git stash list",
    "git stash show",
    "git merge feature",
])
def test_git_non_worktree_or_unprotected_operations_allowed(run_guard, command):
    run, _, _, _, _ = run_guard
    assert run("Bash", {"command": command}) == (0, "")


@pytest.mark.parametrize("command", [
    "git stash drop",
    "git stash clear",
    "git stash create",
    "git stash store abc123",
])
def test_git_stash_unprotected_or_non_worktree_allowed(run_guard, command):
    run, _, _, _, _ = run_guard
    assert run("Bash", {"command": command}) == (0, "")


@pytest.mark.parametrize("command", [
    "git restore --staged --pathspec-from-file=list.txt",
    "git reset --pathspec-from-file=list.txt",
    "git add --pathspec-from-file=list.txt",
    "git commit --trailer 'Agent: port-coder-1' --trailer 'Model: claude-opus-5-5' --trailer 'Effort: medium' --trailer 'Worktree: wo/cli/agent-a281f88e72316a9ad' --pathspec-from-file=list.txt",
])
def test_git_index_only_or_unjudged_pathspec_from_file_allowed(run_guard, command):
    run, _, _, _, _ = run_guard
    assert run("Bash", {"command": command}) == (0, "")


def test_designer_session_is_not_orc(run_guard):
    run, repo, _, _, _ = run_guard
    assert run("Edit", {"file_path": str(repo / "crates/cli/src/main.rs")}, session="Designer-X") == (0, "")


def test_orc_without_manifest_is_not_guarded(run_guard):
    run, repo, _, _, _ = run_guard
    assert run("Edit", {"file_path": str(repo / "crates/cli/src/main.rs")}, with_manifest=False) == (0, "")
