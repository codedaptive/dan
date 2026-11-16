"""Guard writes under the coordinator contract for R-41 item 2."""
import importlib.util
import io
import json
import shutil
import sys
from pathlib import Path

import pytest


HOOKS = Path(__file__).resolve().parents[2] / "share/claude-hooks"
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
    for name in ("zone-guard.py", "zone_guard_absorb.py"):
        shutil.copyfile(HOOKS / name, hooks / name)
    shutil.copyfile(HOOKS.parent / "lane_own_owns.py", share / "lane_own_owns.py")
    if (HOOKS / "git_pathspec.py").exists():
        shutil.copyfile(HOOKS / "git_pathspec.py", hooks / "git_pathspec.py")
    (share / "lane_walls.py").write_text(
        "OWNED_DOC_DIRS = ()\n"
        "def load_walls(*args, **kwargs):\n    raise AssertionError('unexpected load_walls')\n"
        "def refused_by(*args, **kwargs):\n    raise AssertionError('unexpected refused_by')\n"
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
    for module in ("lane_walls", "lane_own_owns", "zone_guard_absorb", "orc_package_refusal", "git_pathspec"):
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


@pytest.mark.parametrize("command", [
    "git rm crates/cli/src/main.rs",
    "git mv crates/cli/src/main.rs crates/cli/src/b.rs",
])
def test_git_removal_and_move_of_package_refused(run_guard, command):
    run, _, _, _, _ = run_guard
    code, stderr = run("Bash", {"command": command})
    assert code == 2
    assert stderr.startswith("Zone guard:")
    assert REASON in stderr


def test_git_rm_dot_from_repository_root_is_refused(run_guard):
    run, repo, _, _, _ = run_guard
    code, stderr = run("Bash", {"command": "git rm -r ."}, cwd=repo)
    assert code == 2
    assert stderr.startswith("Zone guard:")
    assert REASON in stderr


def test_git_rm_top_pathspec_from_subdirectory_is_refused(run_guard):
    run, repo, _, _, _ = run_guard
    code, stderr = run("Bash", {"command": "git rm -r :/"}, cwd=repo / "docs")
    assert code == 2
    assert stderr.startswith("Zone guard:")
    assert REASON in stderr


@pytest.mark.parametrize("command,subdir", [
    ('git rm ":(literal)crates/cli/src/main.rs"', False),
    ('git rm -r ":(glob)crates/cli/*"', False),
    ('git rm -r ":(top)"', True),
    ('git rm ":/crates/cli/src/main.rs"', True),
])
def test_git_rm_magic_pathspec_refused(run_guard, command, subdir):
    run, repo, _, _, _ = run_guard
    code, stderr = run("Bash", {"command": command}, cwd=repo / "docs" if subdir else repo)
    assert code == 2
    assert stderr.startswith("Zone guard:")
    assert REASON in stderr


def test_git_rm_exclude_pathspec_is_skipped(run_guard):
    run, repo, _, _, _ = run_guard
    assert run("Bash", {"command": 'git rm "*" ":!crates/cli"'}, cwd=repo / "docs") == (0, "")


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


def test_designer_session_is_not_orc(run_guard):
    run, repo, _, _, _ = run_guard
    assert run("Edit", {"file_path": str(repo / "crates/cli/src/main.rs")}, session="Designer-X") == (0, "")


def test_orc_without_manifest_is_not_guarded(run_guard):
    run, repo, _, _, _ = run_guard
    assert run("Edit", {"file_path": str(repo / "crates/cli/src/main.rs")}, with_manifest=False) == (0, "")


@pytest.mark.parametrize("command", [
    "git restore crates/cli/src/main.rs",
    "git checkout -- crates/cli/src/main.rs",
    "git checkout HEAD -- crates/cli/src/main.rs",
    "git clean -fd",
    "git reset --hard",
    "git reset --hard HEAD~1",
    "git stash pop",
    "git stash apply",
])
def test_git_worktree_mutations_refused(run_guard, command):
    run, _, _, _, _ = run_guard
    code, stderr = run("Bash", {"command": command})
    assert code == 2
    assert stderr.startswith("Zone guard:")
    assert REASON in stderr


def test_git_restore_top_pathspec_from_subdirectory_refused(run_guard):
    run, repo, _, _, _ = run_guard
    code, stderr = run(
        "Bash", {"command": 'git restore -- ":(top)crates/cli/src/main.rs"'},
        cwd=repo / "docs",
    )
    assert code == 2
    assert stderr.startswith("Zone guard:")
    assert REASON in stderr


def test_git_checkout_existing_package_path_without_separator_refused(run_guard):
    run, repo, _, _, _ = run_guard
    (repo / "crates/cli/src/main.rs").write_text("existing file\n")
    code, stderr = run("Bash", {"command": "git checkout crates/cli/src/main.rs"})
    assert code == 2
    assert stderr.startswith("Zone guard:")
    assert REASON in stderr


def test_git_clean_with_directory_option_from_outside_repo_refused(run_guard, tmp_path):
    run, repo, _, _, _ = run_guard
    code, stderr = run("Bash", {"command": f'git -C "{repo}" clean -fdx'}, cwd=tmp_path)
    assert code == 2
    assert stderr.startswith("Zone guard:")
    assert REASON in stderr


@pytest.mark.parametrize("command", [
    "git checkout -b feature",
    "git checkout main",
    "git restore --staged crates/cli/src/main.rs",
    "git clean -n",
    "git clean --dry-run -d",
    "git reset --soft HEAD~1",
    "git reset HEAD crates/cli/src/main.rs",
    "git stash list",
    "git stash show",
    "git merge feature",
    "git restore docs/x.md",
])
def test_git_non_worktree_or_unprotected_operations_allowed(run_guard, command):
    run, _, _, _, _ = run_guard
    assert run("Bash", {"command": command}) == (0, "")


def test_git_restore_pathspec_before_separator_refused(run_guard):
    run, _, _, _, _ = run_guard
    code, stderr = run("Bash", {"command": "git restore crates/cli/src/main.rs -- docs/x.md"})
    assert code == 2
    assert stderr.startswith("Zone guard:")
    assert REASON in stderr


def test_git_checkout_missing_package_path_without_separator_refused(run_guard):
    run, _, _, _, _ = run_guard
    code, stderr = run("Bash", {"command": "git checkout crates/cli/src/gone.rs"})
    assert code == 2
    assert stderr.startswith("Zone guard:")
    assert REASON in stderr


def test_git_clean_from_subdirectory_judges_repository_root(run_guard):
    run, repo, _, _, _ = run_guard
    code, stderr = run("Bash", {"command": "git clean -fd"}, cwd=repo / "docs")
    assert code == 2
    assert stderr.startswith("Zone guard:")
    assert REASON in stderr


@pytest.mark.parametrize("command,subdir", [
    ("git stash", False),
    ("git stash -u", False),
    ("git stash -m wip", False),
    ("git stash push", False),
    ("git stash push -k", False),
    ("git stash save wip", False),
    ("git stash push crates/cli/src/main.rs", False),
    ("git stash push -- crates/cli/src/main.rs", False),
    ("git stash -- crates/cli/src/main.rs", False),
    ("git stash push -m note crates/cli/src/main.rs", False),
    ("git stash -m x pop", False),
    ("git stash branch tmp", False),
    ('git stash push -- ":(top)crates/cli/src/main.rs"', True),
])
def test_git_stash_worktree_or_protected_path_refused(run_guard, command, subdir):
    run, repo, _, _, _ = run_guard
    code, stderr = run("Bash", {"command": command}, cwd=repo / "docs" if subdir else repo)
    assert code == 2
    assert stderr.startswith("Zone guard:")
    assert REASON in stderr


@pytest.mark.parametrize("command", [
    "git stash push -- docs/x.md",
    "git stash push docs/x.md",
    "git stash push -m crates/cli/x docs/x.md",
    "git stash drop",
    "git stash clear",
    "git stash create",
    "git stash store abc123",
])
def test_git_stash_unprotected_or_non_worktree_allowed(run_guard, command):
    run, _, _, _, _ = run_guard
    assert run("Bash", {"command": command}) == (0, "")


@pytest.mark.parametrize("command,subdir", [
    ("git rm --pathspec-from-file=list.txt", False),
    ("git rm --pathspec-from-file list.txt", False),
    ("git restore --pathspec-from-file=list.txt", False),
    ("git restore --pathspec-from-file list.txt", False),
    ("git checkout HEAD --pathspec-from-file=list.txt", False),
    ("git checkout HEAD --pathspec-from-file list.txt", False),
    ("git stash push --pathspec-from-file=docs/list.txt", False),
    ("git stash push --pathspec-from-file list.txt", False),
    ("git restore --pathspec-from-file=list.txt", True),
])
def test_git_worktree_pathspec_from_file_refused(run_guard, command, subdir):
    run, repo, _, _, _ = run_guard
    code, stderr = run("Bash", {"command": command}, cwd=repo / "docs" if subdir else repo)
    assert code == 2
    assert stderr.startswith("Zone guard:")
    assert REASON in stderr


@pytest.mark.parametrize("command", [
    "git restore --staged --pathspec-from-file=list.txt",
    "git reset --pathspec-from-file=list.txt",
    "git add --pathspec-from-file=list.txt",
    "git commit --trailer 'Agent: port-coder-1' --trailer 'Model: claude-opus-5-5' --trailer 'Effort: medium' --trailer 'Worktree: wo/cli/agent-a281f88e72316a9ad' --pathspec-from-file=list.txt",
    "git mv --pathspec-from-file=list.txt",
])
def test_git_index_only_or_unjudged_pathspec_from_file_allowed(run_guard, command):
    run, _, _, _, _ = run_guard
    assert run("Bash", {"command": command}) == (0, "")
