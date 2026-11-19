import importlib.util
import posixpath
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("part_folders", ROOT / "share" / "claude-hooks" / "part_folders.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
part_folders = module.part_folders


def resolve(path, cwd):
    return posixpath.normpath(posixpath.join(cwd, path))


def test_parts_without_cd_all_use_the_original_folder():
    parts = [("pwd", ["pwd"], ";"), ("git status", ["git", "status"], "")]
    assert list(part_folders(parts, "/work", "/home/user", resolve)) == [
        ("pwd", ["pwd"], "/work"),
        ("git status", ["git", "status"], "/work"),
    ]


def test_later_relative_cd_is_resolved_against_the_previous_folder():
    parts = [("cd one", ["cd", "one"], ";"), ("cd ../two", ["cd", "../two"], "&&"), ("pwd", ["pwd"], "")]
    assert list(part_folders(parts, "/work", "/home/user", resolve)) == [
        ("cd one", ["cd", "one"], "/work"),
        ("cd ../two", ["cd", "../two"], "/work/one"),
        ("pwd", ["pwd"], "/work/two"),
    ]


def test_cd_with_only_options_sends_following_parts_home():
    parts = [("cd -P", ["cd", "-P"], ";"), ("pwd", ["pwd"], "")]
    assert list(part_folders(parts, "/work", "/home/user", resolve)) == [
        ("cd -P", ["cd", "-P"], "/work"), ("pwd", ["pwd"], "/home/user")
    ]


def test_bare_cd_sends_following_parts_home():
    parts = [("cd", ["cd"], ";"), ("pwd", ["pwd"], "")]
    assert list(part_folders(parts, "/work", "/home/user", resolve)) == [
        ("cd", ["cd"], "/work"), ("pwd", ["pwd"], "/home/user")
    ]


def test_cd_dash_leaves_the_folder_unchanged():
    parts = [("cd -", ["cd", "-"], ";"), ("pwd", ["pwd"], "")]
    assert list(part_folders(parts, "/work", "/home/user", resolve)) == [
        ("cd -", ["cd", "-"], "/work"), ("pwd", ["pwd"], "/work")
    ]


def test_assignment_prefixes_do_not_hide_cd():
    parts = [("VAR=x cd repo", ["VAR=x", "cd", "repo"], ";"), ("pwd", ["pwd"], "")]
    assert list(part_folders(parts, "/work", "/home/user", resolve)) == [
        ("VAR=x cd repo", ["VAR=x", "cd", "repo"], "/work"), ("pwd", ["pwd"], "/work/repo")
    ]


def test_cd_uses_the_last_directory_after_ignoring_options():
    parts = [("cd first -P second", ["cd", "first", "-P", "second"], ";"), ("pwd", ["pwd"], "")]
    assert list(part_folders(parts, "/work", "/home/user", resolve)) == [
        ("cd first -P second", ["cd", "first", "-P", "second"], "/work"),
        ("pwd", ["pwd"], "/work/second"),
    ]


def test_empty_parts_yield_nothing():
    assert list(part_folders([], "/work", "/home/user", resolve)) == []


def test_cd_before_pipe_does_not_change_later_folder():
    parts = [("cd one", ["cd", "one"], "|"), ("git commit", ["git", "commit"], "")]
    assert list(part_folders(parts, "/work", "/home/user", resolve)) == [
        ("cd one", ["cd", "one"], "/work"),
        ("git commit", ["git", "commit"], "/work"),
    ]


def test_cd_after_pipe_does_not_change_later_folder():
    parts = [("pwd", ["pwd"], "|"), ("cd one", ["cd", "one"], ";"),
             ("git commit", ["git", "commit"], "")]
    assert list(part_folders(parts, "/work", "/home/user", resolve)) == [
        ("pwd", ["pwd"], "/work"),
        ("cd one", ["cd", "one"], "/work"),
        ("git commit", ["git", "commit"], "/work"),
    ]


def test_background_cd_does_not_change_later_folder():
    parts = [("cd one", ["cd", "one"], "&"), ("git commit", ["git", "commit"], "")]
    assert list(part_folders(parts, "/work", "/home/user", resolve)) == [
        ("cd one", ["cd", "one"], "/work"),
        ("git commit", ["git", "commit"], "/work"),
    ]


def test_cd_before_pipe_with_stderr_does_not_change_later_folder():
    parts = [("cd one", ["cd", "one"], "|&"), ("cat", ["cat"], ";"), ("pwd", ["pwd"], "")]
    assert list(part_folders(parts, "/work", "/home/user", resolve)) == [
        ("cd one", ["cd", "one"], "/work"),
        ("cat", ["cat"], "/work"),
        ("pwd", ["pwd"], "/work"),
    ]


def test_background_command_after_cd_runs_in_changed_folder():
    parts = [("cd one", ["cd", "one"], "&&"), ("git commit", ["git", "commit"], "&"), ("", [], "")]
    assert list(part_folders(parts, "/work", "/home/user", resolve)) == [
        ("cd one", ["cd", "one"], "/work"),
        ("git commit", ["git", "commit"], "/work/one"),
        ("", [], "/work"),
    ]


def test_cd_or_runs_one_part_in_original_folder_then_carries_cd():
    parts = [("cd one", ["cd", "one"], "||"), ("exit 1", ["exit", "1"], ";"),
             ("git commit", ["git", "commit"], "")]
    assert list(part_folders(parts, "/work", "/home/user", resolve)) == [
        ("cd one", ["cd", "one"], "/work"),
        ("exit 1", ["exit", "1"], "/work"),
        ("git commit", ["git", "commit"], "/work/one"),
    ]


def test_pipeline_after_cd_runs_both_parts_in_changed_folder():
    parts = [("cd one", ["cd", "one"], ";"), ("git a", ["git", "a"], "|"),
             ("git b", ["git", "b"], "")]
    assert list(part_folders(parts, "/work", "/home/user", resolve)) == [
        ("cd one", ["cd", "one"], "/work"),
        ("git a", ["git", "a"], "/work/one"),
        ("git b", ["git", "b"], "/work/one"),
    ]


def test_cd_after_stderr_pipe_does_not_carry():
    parts = [("a", ["a"], "|&"), ("cd one", ["cd", "one"], ";"), ("cmd", ["cmd"], "")]
    assert list(part_folders(parts, "/work", "/home/user", resolve)) == [
        ("a", ["a"], "/work"), ("cd one", ["cd", "one"], "/work"), ("cmd", ["cmd"], "/work")]


def test_cd_or_cd_keeps_first_folder():
    parts = [("cd one", ["cd", "one"], "||"), ("cd two", ["cd", "two"], ";"), ("cmd", ["cmd"], "")]
    assert list(part_folders(parts, "/work", "/home/user", resolve)) == [
        ("cd one", ["cd", "one"], "/work"), ("cd two", ["cd", "two"], "/work"), ("cmd", ["cmd"], "/work/one")]


def test_cd_or_two_cds_keeps_first_folder():
    parts = [("cd one", ["cd", "one"], "||"), ("cd two", ["cd", "two"], "||"),
             ("cd three", ["cd", "three"], ";"), ("cmd", ["cmd"], "")]
    assert list(part_folders(parts, "/work", "/home/user", resolve)) == [
        ("cd one", ["cd", "one"], "/work"), ("cd two", ["cd", "two"], "/work"),
        ("cd three", ["cd", "three"], "/work"), ("cmd", ["cmd"], "/work/one")]


def test_cd_or_cd_or_commit_judges_commit_before_first_cd():
    parts = [("cd one", ["cd", "one"], "||"), ("cd two", ["cd", "two"], "||"),
             ("git commit", ["git", "commit"], "")]
    assert list(part_folders(parts, "/work", "/home/user", resolve)) == [
        ("cd one", ["cd", "one"], "/work"), ("cd two", ["cd", "two"], "/work"),
        ("git commit", ["git", "commit"], "/work")]


def test_cd_or_pipeline_judges_both_parts_before_cd_then_carries_cd():
    parts = [("cd one", ["cd", "one"], "||"), ("a", ["a"], "|"), ("b", ["b"], ";"),
             ("git commit", ["git", "commit"], "")]
    assert list(part_folders(parts, "/work", "/home/user", resolve)) == [
        ("cd one", ["cd", "one"], "/work"), ("a", ["a"], "/work"), ("b", ["b"], "/work"),
        ("git commit", ["git", "commit"], "/work/one")]


def test_cd_or_command_and_command_carries_first_cd():
    parts = [("cd one", ["cd", "one"], "||"), ("a", ["a"], "&&"), ("cmd", ["cmd"], "")]
    assert list(part_folders(parts, "/work", "/home/user", resolve)) == [
        ("cd one", ["cd", "one"], "/work"), ("a", ["a"], "/work"), ("cmd", ["cmd"], "/work/one")]


def test_command_or_cd_carries_cd():
    parts = [("a", ["a"], "||"), ("cd one", ["cd", "one"], ";"), ("cmd", ["cmd"], "")]
    assert list(part_folders(parts, "/work", "/home/user", resolve)) == [
        ("a", ["a"], "/work"), ("cd one", ["cd", "one"], "/work"), ("cmd", ["cmd"], "/work/one")]


def test_command_and_cd_carries_cd():
    parts = [("a", ["a"], "&&"), ("cd one", ["cd", "one"], ";"), ("cmd", ["cmd"], "")]
    assert list(part_folders(parts, "/work", "/home/user", resolve)) == [
        ("a", ["a"], "/work"), ("cd one", ["cd", "one"], "/work"), ("cmd", ["cmd"], "/work/one")]


def test_cd_and_background_command_restores_list_start():
    parts = [("cd one", ["cd", "one"], "&&"), ("a", ["a"], "&"), ("cmd", ["cmd"], "")]
    assert list(part_folders(parts, "/work", "/home/user", resolve)) == [
        ("cd one", ["cd", "one"], "/work"), ("a", ["a"], "/work/one"), ("cmd", ["cmd"], "/work")]


def test_background_after_semicolon_keeps_earlier_cd():
    parts = [("cd one", ["cd", "one"], ";"), ("a", ["a"], "&"), ("cmd", ["cmd"], "")]
    assert list(part_folders(parts, "/work", "/home/user", resolve)) == [
        ("cd one", ["cd", "one"], "/work"), ("a", ["a"], "/work/one"), ("cmd", ["cmd"], "/work/one")]


def test_cd_or_background_restores_list_start():
    parts = [("cd one", ["cd", "one"], "||"), ("a", ["a"], "&"), ("cmd", ["cmd"], "")]
    assert list(part_folders(parts, "/work", "/home/user", resolve)) == [
        ("cd one", ["cd", "one"], "/work"), ("a", ["a"], "/work"), ("cmd", ["cmd"], "/work")]


def test_cd_skips_fd_duplication():
    parts = [("cd one 2>&1", ["cd", "one", "2>&1"], ";"), ("cmd", ["cmd"], "")]
    assert list(part_folders(parts, "/work", "/home/user", resolve)) == [
        ("cd one 2>&1", ["cd", "one", "2>&1"], "/work"), ("cmd", ["cmd"], "/work/one")]


def test_cd_skips_glued_write_redirect():
    parts = [("cd one >/dev/null", ["cd", "one", ">/dev/null"], ";"), ("cmd", ["cmd"], "")]
    assert list(part_folders(parts, "/work", "/home/user", resolve)) == [
        ("cd one >/dev/null", ["cd", "one", ">/dev/null"], "/work"), ("cmd", ["cmd"], "/work/one")]


def test_cd_skips_separate_write_redirect_operand():
    parts = [("cd one 2> /dev/null", ["cd", "one", "2>", "/dev/null"], ";"), ("cmd", ["cmd"], "")]
    assert list(part_folders(parts, "/work", "/home/user", resolve)) == [
        ("cd one 2> /dev/null", ["cd", "one", "2>", "/dev/null"], "/work"), ("cmd", ["cmd"], "/work/one")]


def test_cd_with_only_redirect_goes_home():
    parts = [("cd 2>/dev/null", ["cd", "2>/dev/null"], ";"), ("cmd", ["cmd"], "")]
    assert list(part_folders(parts, "/work", "/home/user", resolve)) == [
        ("cd 2>/dev/null", ["cd", "2>/dev/null"], "/work"), ("cmd", ["cmd"], "/home/user")]

