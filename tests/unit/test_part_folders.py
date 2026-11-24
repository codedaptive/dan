import importlib.util
import posixpath
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("part_folders", ROOT / "share" / "claude-hooks" / "part_folders.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
part_folders = module.part_folders


def resolve(path, cwd):
    return posixpath.normpath(posixpath.join(cwd, path))


@pytest.mark.parametrize("parts, expected", [
    pytest.param([("pwd", ["pwd"], ";"), ("git status", ["git", "status"], "")], [ ("pwd", ["pwd"], "/work"), ("git status", ["git", "status"], "/work"), ], id="parts_without_cd_all_use_the_original_folder"),
    pytest.param([("cd one", ["cd", "one"], ";"), ("cd ../two", ["cd", "../two"], "&&"), ("pwd", ["pwd"], "")], [ ("cd one", ["cd", "one"], "/work"), ("cd ../two", ["cd", "../two"], "/work/one"), ("pwd", ["pwd"], "/work/two"), ], id="later_relative_cd_is_resolved_against_the_previous_folder"),
    pytest.param([("cd -P", ["cd", "-P"], ";"), ("pwd", ["pwd"], "")], [ ("cd -P", ["cd", "-P"], "/work"), ("pwd", ["pwd"], "/home/user") ], id="cd_with_only_options_sends_following_parts_home"),
    pytest.param([("cd", ["cd"], ";"), ("pwd", ["pwd"], "")], [ ("cd", ["cd"], "/work"), ("pwd", ["pwd"], "/home/user") ], id="bare_cd_sends_following_parts_home"),
    pytest.param([("cd -", ["cd", "-"], ";"), ("pwd", ["pwd"], "")], [ ("cd -", ["cd", "-"], "/work"), ("pwd", ["pwd"], "/work") ], id="cd_dash_leaves_the_folder_unchanged"),
    pytest.param([("VAR=x cd repo", ["VAR=x", "cd", "repo"], ";"), ("pwd", ["pwd"], "")], [ ("VAR=x cd repo", ["VAR=x", "cd", "repo"], "/work"), ("pwd", ["pwd"], "/work/repo") ], id="assignment_prefixes_do_not_hide_cd"),
    pytest.param([("cd first -P second", ["cd", "first", "-P", "second"], ";"), ("pwd", ["pwd"], "")], [ ("cd first -P second", ["cd", "first", "-P", "second"], "/work"), ("pwd", ["pwd"], "/work/second"), ], id="cd_uses_the_last_directory_after_ignoring_options"),
    pytest.param([], [], id="empty_parts_yield_nothing"),
    pytest.param([("cd one", ["cd", "one"], "|"), ("git commit", ["git", "commit"], "")], [ ("cd one", ["cd", "one"], "/work"), ("git commit", ["git", "commit"], "/work"), ], id="cd_before_pipe_does_not_change_later_folder"),
    pytest.param([("pwd", ["pwd"], "|"), ("cd one", ["cd", "one"], ";"), ("git commit", ["git", "commit"], "")], [ ("pwd", ["pwd"], "/work"), ("cd one", ["cd", "one"], "/work"), ("git commit", ["git", "commit"], "/work"), ], id="cd_after_pipe_does_not_change_later_folder"),
    pytest.param([("cd one", ["cd", "one"], "&"), ("git commit", ["git", "commit"], "")], [ ("cd one", ["cd", "one"], "/work"), ("git commit", ["git", "commit"], "/work"), ], id="background_cd_does_not_change_later_folder"),
    pytest.param([("cd one", ["cd", "one"], "|&"), ("cat", ["cat"], ";"), ("pwd", ["pwd"], "")], [ ("cd one", ["cd", "one"], "/work"), ("cat", ["cat"], "/work"), ("pwd", ["pwd"], "/work"), ], id="cd_before_pipe_with_stderr_does_not_change_later_folder"),
    pytest.param([("cd one", ["cd", "one"], "&&"), ("git commit", ["git", "commit"], "&"), ("", [], "")], [ ("cd one", ["cd", "one"], "/work"), ("git commit", ["git", "commit"], "/work/one"), ("", [], "/work"), ], id="background_command_after_cd_runs_in_changed_folder"),
    pytest.param([("cd one", ["cd", "one"], "||"), ("exit 1", ["exit", "1"], ";"), ("git commit", ["git", "commit"], "")], [ ("cd one", ["cd", "one"], "/work"), ("exit 1", ["exit", "1"], "/work"), ("git commit", ["git", "commit"], "/work/one"), ], id="cd_or_runs_one_part_in_original_folder_then_carries_cd"),
    pytest.param([("cd one", ["cd", "one"], ";"), ("git a", ["git", "a"], "|"), ("git b", ["git", "b"], "")], [ ("cd one", ["cd", "one"], "/work"), ("git a", ["git", "a"], "/work/one"), ("git b", ["git", "b"], "/work/one"), ], id="pipeline_after_cd_runs_both_parts_in_changed_folder"),
    pytest.param([("a", ["a"], "|&"), ("cd one", ["cd", "one"], ";"), ("cmd", ["cmd"], "")], [ ("a", ["a"], "/work"), ("cd one", ["cd", "one"], "/work"), ("cmd", ["cmd"], "/work")], id="cd_after_stderr_pipe_does_not_carry"),
    pytest.param([("cd one", ["cd", "one"], "||"), ("cd two", ["cd", "two"], ";"), ("cmd", ["cmd"], "")], [ ("cd one", ["cd", "one"], "/work"), ("cd two", ["cd", "two"], "/work"), ("cmd", ["cmd"], "/work/one")], id="cd_or_cd_keeps_first_folder"),
    pytest.param([("cd one", ["cd", "one"], "||"), ("cd two", ["cd", "two"], "||"), ("cd three", ["cd", "three"], ";"), ("cmd", ["cmd"], "")], [ ("cd one", ["cd", "one"], "/work"), ("cd two", ["cd", "two"], "/work"), ("cd three", ["cd", "three"], "/work"), ("cmd", ["cmd"], "/work/one")], id="cd_or_two_cds_keeps_first_folder"),
    pytest.param([("cd one", ["cd", "one"], "||"), ("cd two", ["cd", "two"], "||"), ("git commit", ["git", "commit"], "")], [ ("cd one", ["cd", "one"], "/work"), ("cd two", ["cd", "two"], "/work"), ("git commit", ["git", "commit"], "/work")], id="cd_or_cd_or_commit_judges_commit_before_first_cd"),
    pytest.param([("cd one", ["cd", "one"], "||"), ("a", ["a"], "|"), ("b", ["b"], ";"), ("git commit", ["git", "commit"], "")], [ ("cd one", ["cd", "one"], "/work"), ("a", ["a"], "/work"), ("b", ["b"], "/work"), ("git commit", ["git", "commit"], "/work/one")], id="cd_or_pipeline_judges_both_parts_before_cd_then_carries_cd"),
    pytest.param([("cd one", ["cd", "one"], "||"), ("a", ["a"], "&&"), ("cmd", ["cmd"], "")], [ ("cd one", ["cd", "one"], "/work"), ("a", ["a"], "/work"), ("cmd", ["cmd"], "/work/one")], id="cd_or_command_and_command_carries_first_cd"),
    pytest.param([("a", ["a"], "||"), ("cd one", ["cd", "one"], ";"), ("cmd", ["cmd"], "")], [ ("a", ["a"], "/work"), ("cd one", ["cd", "one"], "/work"), ("cmd", ["cmd"], "/work/one")], id="command_or_cd_carries_cd"),
    pytest.param([("a", ["a"], "&&"), ("cd one", ["cd", "one"], ";"), ("cmd", ["cmd"], "")], [ ("a", ["a"], "/work"), ("cd one", ["cd", "one"], "/work"), ("cmd", ["cmd"], "/work/one")], id="command_and_cd_carries_cd"),
    pytest.param([("cd one", ["cd", "one"], "&&"), ("a", ["a"], "&"), ("cmd", ["cmd"], "")], [ ("cd one", ["cd", "one"], "/work"), ("a", ["a"], "/work/one"), ("cmd", ["cmd"], "/work")], id="cd_and_background_command_restores_list_start"),
    pytest.param([("cd one", ["cd", "one"], ";"), ("a", ["a"], "&"), ("cmd", ["cmd"], "")], [ ("cd one", ["cd", "one"], "/work"), ("a", ["a"], "/work/one"), ("cmd", ["cmd"], "/work/one")], id="background_after_semicolon_keeps_earlier_cd"),
    pytest.param([("cd one", ["cd", "one"], "||"), ("a", ["a"], "&"), ("cmd", ["cmd"], "")], [ ("cd one", ["cd", "one"], "/work"), ("a", ["a"], "/work"), ("cmd", ["cmd"], "/work")], id="cd_or_background_restores_list_start"),
    pytest.param([("cd one 2>&1", ["cd", "one", "2>&1"], ";"), ("cmd", ["cmd"], "")], [ ("cd one 2>&1", ["cd", "one", "2>&1"], "/work"), ("cmd", ["cmd"], "/work/one")], id="cd_skips_fd_duplication"),
    pytest.param([("cd one >/dev/null", ["cd", "one", ">/dev/null"], ";"), ("cmd", ["cmd"], "")], [ ("cd one >/dev/null", ["cd", "one", ">/dev/null"], "/work"), ("cmd", ["cmd"], "/work/one")], id="cd_skips_glued_write_redirect"),
    pytest.param([("cd one 2> /dev/null", ["cd", "one", "2>", "/dev/null"], ";"), ("cmd", ["cmd"], "")], [ ("cd one 2> /dev/null", ["cd", "one", "2>", "/dev/null"], "/work"), ("cmd", ["cmd"], "/work/one")], id="cd_skips_separate_write_redirect_operand"),
    pytest.param([("cd 2>/dev/null", ["cd", "2>/dev/null"], ";"), ("cmd", ["cmd"], "")], [ ("cd 2>/dev/null", ["cd", "2>/dev/null"], "/work"), ("cmd", ["cmd"], "/home/user")], id="cd_with_only_redirect_goes_home"),
    pytest.param([("cd $ONE", ["cd", "$ONE"], ";"), ("pwd", ["pwd"], "")], [("cd $ONE", ["cd", "$ONE"], "/work"), ("pwd", ["pwd"], "/work/one")], id="cd_variable_is_expanded"),
    pytest.param([("cd ${ONE}/two", ["cd", "${ONE}/two"], ";"), ("pwd", ["pwd"], "")], [("cd ${ONE}/two", ["cd", "${ONE}/two"], "/work"), ("pwd", ["pwd"], "/work/one/two")], id="cd_braced_variable_is_expanded"),
    pytest.param([("cd $NOPE/..", ["cd", "$NOPE/.."], ";"), ("pwd", ["pwd"], "")], [("cd $NOPE/..", ["cd", "$NOPE/.."], "/work"), ("pwd", ["pwd"], "$NOPE/..")], id="cd_unset_variable_is_unknown_not_normalised"),
    pytest.param([("cd {a,/abs}", ["cd", "{a,/abs}"], ";"), ("pwd", ["pwd"], "")], [("cd {a,/abs}", ["cd", "{a,/abs}"], "/work"), ("pwd", ["pwd"], "{a,/abs}")], id="cd_brace_multiple_dirs_is_unknown"),
    pytest.param([("cd {a,b}", ["cd", "{a,b}"], ";"), ("cd ..", ["cd", ".."], ";"), ("pwd", ["pwd"], "")], [("cd {a,b}", ["cd", "{a,b}"], "/work"), ("cd ..", ["cd", ".."], "{a,b}"), ("pwd", ["pwd"], "{a,b}")], id="cd_brace_unknown_folder_lasts_past_a_relative_cd"),
    pytest.param([("cd {1..1}/two", ["cd", "{1..1}/two"], ";"), ("pwd", ["pwd"], "")], [("cd {1..1}/two", ["cd", "{1..1}/two"], "/work"), ("pwd", ["pwd"], "/work/1/two")], id="cd_brace_single_dir_goes_there"),
    pytest.param([("cd `pwd`", ["cd", "`pwd`"], ";"), ("pwd", ["pwd"], "")], [("cd `pwd`", ["cd", "`pwd`"], "/work"), ("pwd", ["pwd"], "`pwd`")], id="cd_backtick_is_unknown"),
    pytest.param([("cd $NOPE", ["cd", "$NOPE"], ";"), ("cd ..", ["cd", ".."], ";"), ("a", ["a"], ";"), ("cd /abs", ["cd", "/abs"], ";"), ("b", ["b"], "")], [("cd $NOPE", ["cd", "$NOPE"], "/work"), ("cd ..", ["cd", ".."], "$NOPE"), ("a", ["a"], "$NOPE"), ("cd /abs", ["cd", "/abs"], "$NOPE"), ("b", ["b"], "/abs")], id="unknown_folder_lasts_until_an_absolute_cd"),
    pytest.param([("command cd one", ["command", "cd", "one"], ";"), ("pwd", ["pwd"], "")], [("command cd one", ["command", "cd", "one"], "/work"), ("pwd", ["pwd"], "/work/one")], id="command_cd_moves_the_folder"),
    pytest.param([("time -p cd one", ["time", "-p", "cd", "one"], ";"), ("pwd", ["pwd"], "")], [("time -p cd one", ["time", "-p", "cd", "one"], "/work"), ("pwd", ["pwd"], "/work/one")], id="time_cd_moves_the_folder"),
    pytest.param([("nohup cd one", ["nohup", "cd", "one"], ";"), ("pwd", ["pwd"], "")], [("nohup cd one", ["nohup", "cd", "one"], "/work"), ("pwd", ["pwd"], "/work")], id="nohup_cd_moves_nothing"),
    pytest.param([("env cd one", ["env", "cd", "one"], ";"), ("pwd", ["pwd"], "")], [("env cd one", ["env", "cd", "one"], "/work"), ("pwd", ["pwd"], "/work")], id="env_cd_moves_nothing"),
    pytest.param([("noglob cd one", ["noglob", "cd", "one"], ";"), ("pwd", ["pwd"], "")], [("noglob cd one", ["noglob", "cd", "one"], "/work"), ("pwd", ["pwd"], "/work/one")], id="noglob_cd_moves_the_folder"),
    pytest.param([("nocorrect cd one", ["nocorrect", "cd", "one"], ";"), ("pwd", ["pwd"], "")], [("nocorrect cd one", ["nocorrect", "cd", "one"], "/work"), ("pwd", ["pwd"], "/work/one")], id="nocorrect_cd_moves_the_folder"),
    pytest.param([("builtin cd one", ["builtin", "cd", "one"], ";"), ("pwd", ["pwd"], "")], [("builtin cd one", ["builtin", "cd", "one"], "/work"), ("pwd", ["pwd"], "/work/one")], id="builtin_cd_moves_the_folder"),
    pytest.param([("! cd one", ["!", "cd", "one"], ";"), ("pwd", ["pwd"], "")], [("! cd one", ["!", "cd", "one"], "/work"), ("pwd", ["pwd"], "/work/one")], id="negated_cd_moves_the_folder"),
    pytest.param([("! cd one", ["!", "cd", "one"], "&&"), ("a", ["a"], ";"), ("b", ["b"], "")], [("! cd one", ["!", "cd", "one"], "/work"), ("a", ["a"], "/work"), ("b", ["b"], "/work/one")], id="negated_cd_and_runs_one_part_in_original_folder"),
    pytest.param([("! cd one", ["!", "cd", "one"], "||"), ("a", ["a"], "")], [("! cd one", ["!", "cd", "one"], "/work"), ("a", ["a"], "/work/one")], id="negated_cd_or_runs_in_changed_folder"),
    pytest.param([("! ! cd one", ["!", "!", "cd", "one"], "||"), ("a", ["a"], ";"), ("b", ["b"], "")], [("! ! cd one", ["!", "!", "cd", "one"], "/work"), ("a", ["a"], "/work"), ("b", ["b"], "/work/one")], id="twice_negated_cd_or_runs_in_original_folder"),
])
def test_part_folders(parts, expected):
    assert list(part_folders(parts, "/work", "/home/user", resolve, {"ONE": "one"})) == expected


def test_part_folders_reads_variables_set_while_judging():
    variables = {}
    parts = part_folders([("export ONE=one", ["export", "ONE=one"], ";"), ("cd $ONE", ["cd", "$ONE"], ";"),
                          ("pwd", ["pwd"], "")], "/work", "/home/user", resolve, variables)
    folders = []
    for _, words, folder in parts:
        folders.append(folder)
        if words[0] == "export":
            variables["ONE"] = "one"
    assert folders == ["/work", "/work", "/work/one"]
