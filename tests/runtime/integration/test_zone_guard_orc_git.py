"""The orc zone's git rm, mv, restore, checkout, clean, reset and stash under R-41 item 2.

Each case here is refused or passed by orc_pathspec or git_top: the refusals of rm, mv,
restore, checkout, clean, reset and stash, the pathspec-from-file top checks, the allowed cases whose
pathspec is judged and holds no package, and the exclude pathspec that orc_pathspec skips. They run the real zone-guard.py with the real orc_pathspec.py, git_top.py and orc_* git helpers.
The orc git cases that return before any orc_pathspec or git_top call, with those faked to fail on use, are in
tests/runtime/test_zone_guard_orc_packages.py.
"""
import importlib.util
import io
import json
import os
import shutil
import sys
from pathlib import Path

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only (D281); run with CODETEAM_TEST_GROUP=integration",
)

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
    ORC_HELPERS = ("orc_from_file.py", "orc_index_only.py", "orc_git_paths.py", "orc_stash_words.py",
                   "orc_rewrites_worktree.py", "orc_judge_pathspec.py", "orc_judge_top.py",
                   "orc_judge_from_file.py", "orc_git_stash.py", "orc_git_worktree.py", "orc_git_refusal.py")
    for name in ("zone-guard.py", "zone_guard_absorb.py", "zone_guard_own_name.py", "orc_pathspec.py", "git_top.py",
                 "make_dir_refusal.py", *ORC_HELPERS):
        shutil.copyfile(HOOKS / name, hooks / name)
    shutil.copyfile(HOOKS.parent / "lane_own_owns.py", share / "lane_own_owns.py")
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
    "git checkout main",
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
])
def test_git_stash_unprotected_or_non_worktree_allowed(run_guard, command):
    run, _, _, _, _ = run_guard
    assert run("Bash", {"command": command}) == (0, "")


@pytest.mark.parametrize("command,subdir", [
    ("git rm --pathspec-from-file=list.txt", False),
    ("git rm --pathspec-from-file list.txt", False),
    ("git mv --pathspec-from-file=list.txt", False),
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
