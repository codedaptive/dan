import json
from unittest.mock import Mock

import pytest

from codeteam_failing_test_callees import failing_test_callees


def complete_answer(targets=None, callees=None):
    callees = callees or []
    return {"symbol": "test_one", "targets": targets or [], "definitions": [
        {"definition": {"filePath": "tests/test_a.py"}, "callees": callees,
         "total": len(callees), "limit": 10000, "truncated": False}],
        "callees": callees, "total": len(callees), "limit": 10000, "truncated": False}


@pytest.mark.parametrize("targets, callees, frames", [
    (["src/a.py"], ["{tree}/src/b.py", "src/a.py", "/usr/lib/external.py", "../outside.py"],
     [["src/a.py", None], ["src/b.py", None]]),
    (["src/missing.py"], [], []),
], ids=["relative-deduplicated-in-tree", "missing-target-inside-tree-dropped"])
def test_targets_and_callees_are_relative_deduplicated_and_in_tree(tmp_path, targets, callees, frames):
    (tmp_path / ".codegraph").mkdir()
    (tmp_path / "src").mkdir()
    (tmp_path / "src/a.py").touch()
    (tmp_path / "src/b.py").touch()
    run = Mock(return_value=json.dumps(complete_answer(
        [{"filePath": path} for path in targets],
        [{"filePath": path.replace("{tree}", str(tmp_path))} for path in callees])))
    assert failing_test_callees(tmp_path, ["tests/test_a.py::Suite.test_one()"], run) == (frames, [])
    run.assert_called_once_with(["codegraph", "callees", "test_one", "-p", str(tmp_path), "-j", "-l", "10000"])


def test_none_and_bad_json_are_ignored_per_test(tmp_path):
    (tmp_path / ".codegraph").mkdir()
    (tmp_path / "ok.py").touch()
    run = Mock(side_effect=[None, "not json", json.dumps(complete_answer(callees=[{"filePath": "ok.py"}]))])
    assert failing_test_callees(tmp_path, ["a::test_a", "b::test_b", "c::test_c"], run) == (
        [["ok.py", None]], ["a::test_a", "b::test_b"])
    assert [call.args[0][2] for call in run.call_args_list] == ["test_a", "test_b", "test_c"]


def test_repo_index_is_used_when_tree_has_no_index_and_only_existing_tree_files_count(tmp_path):
    repo = tmp_path / "repo"
    tree = repo / "worktree"
    (repo / ".codegraph").mkdir(parents=True)
    (tree / "src").mkdir(parents=True)
    (tree / "src/a.py").touch()
    (repo / "repo-only.py").touch()
    run = Mock(return_value=json.dumps(complete_answer(
        [{"filePath": "worktree/src/a.py"}], [{"filePath": str(tree / "src/a.py")},
        {"filePath": "worktree/src/missing.py"}, {"filePath": "repo-only.py"}])))
    assert failing_test_callees(tree, ["tests/test_a.py::test_one"], run=run, repo=repo) == ([["src/a.py", None]], [])
    run.assert_called_once_with(["codegraph", "callees", "test_one", "-p", str(repo), "-j", "-l", "10000"])


@pytest.mark.parametrize("repo", [None, "repo"], ids=["no-repo", "repo-without-index"])
def test_no_index_in_tree_or_repo_never_runs_codegraph(tmp_path, repo):
    repo = repo and tmp_path / repo
    if repo:
        repo.mkdir()
    run = Mock()
    assert failing_test_callees(tmp_path, ["tests/test_a.py::test_one"], run=run, repo=repo) == ([], [])
    run.assert_not_called()


def test_tree_index_takes_precedence_over_repo_index(tmp_path):
    tree = tmp_path / "tree"
    repo = tmp_path / "repo"
    (tree / ".codegraph").mkdir(parents=True)
    (repo / ".codegraph").mkdir(parents=True)
    (tree / "a.py").touch()
    run = Mock(return_value=json.dumps(complete_answer([{"filePath": "a.py"}])))
    assert failing_test_callees(tree, ["test_one"], run=run, repo=repo) == ([["a.py", None]], [])
    run.assert_called_once_with(["codegraph", "callees", "test_one", "-p", str(tree), "-j", "-l", "10000"])


def test_repo_relative_path_is_kept_when_tree_has_it_and_dropped_when_not(tmp_path):
    tree = tmp_path / "tree"
    repo = tmp_path / "repo"
    (tree / "src").mkdir(parents=True)
    (repo / ".codegraph").mkdir(parents=True)
    (repo / "src").mkdir()
    (tree / "src/a.py").touch()
    (repo / "src/a.py").touch()
    (repo / "src/gone.py").touch()
    run = Mock(return_value=json.dumps(complete_answer(
        [{"filePath": "src/a.py"}], [{"filePath": str(repo / "src/gone.py")}])) )
    assert failing_test_callees(tree, ["test_one"], run=run, repo=repo) == ([["src/a.py", None]], [])
    run.assert_called_once_with(["codegraph", "callees", "test_one", "-p", str(repo), "-j", "-l", "10000"])


def test_complete_answer_without_targets_and_with_extra_callees(tmp_path):
    (tmp_path / ".codegraph").mkdir()
    (tmp_path / "ok.py").touch()
    answer = complete_answer(callees=[{"filePath": "ok.py"}])
    del answer["targets"]
    answer["total"] = 0
    answer["definitions"][0]["total"] = 0
    run = Mock(return_value=json.dumps(answer))
    assert failing_test_callees(tmp_path, ["test_one"], run) == ([["ok.py", None]], [])


@pytest.mark.parametrize("bad", [
    pytest.param(json.dumps({**complete_answer([{"filePath": "partial.py"}], [{"filePath": "partial.py"}]),
                             "truncated": True}), id="codegraph-incomplete"),
    pytest.param('ℹ Symbol "x" not found\n', id="not-found"),
])
def test_incomplete_answer_discards_all_its_paths_but_keeps_complete_answers(tmp_path, bad):
    (tmp_path / ".codegraph").mkdir()
    (tmp_path / "partial.py").touch()
    (tmp_path / "ok.py").touch()
    good = json.dumps(complete_answer(callees=[{"filePath": "ok.py"}]))
    run = Mock(side_effect=[bad, good])
    assert failing_test_callees(tmp_path, ["a::test_bad", "b::test_good", "a::test_bad"], run) == (
        [["ok.py", None]], ["a::test_bad"])


@pytest.mark.parametrize("names", [
    pytest.param(["tests/x.py::test_y[case]"], id="simple"),
    pytest.param(["tests/x.py::C::test_y[1.5]"], id="class-and-dot"),
    pytest.param(["tests/x.py::test_y[a/b]"], id="slash"),
    pytest.param(["tests/x[1].py::test_y[case]"], id="bracket-in-path"),
    pytest.param(["tests/x.py::test_y[a::b]"], id="separator-in-case"),
    pytest.param(["tests/x.py::test_y[a[1]]"], id="nested-brackets"),
    pytest.param(["__tests__/a.test.ts > d > t", "a name with spaces", "tests/x.py::test_y"], id="skip-non-identifiers"),
    pytest.param(["__tests__/a.test.ts > d > t", "a name with spaces", "tests/x.py::test_y[case]"], id="skip-with-case"),
    pytest.param(["tests/x.py::test_y[first]", "tests/x.py::test_y[second]"], id="shared-query"),
])
def test_identifiers_and_paramnames_query(tmp_path, names):
    (tmp_path / ".codegraph").mkdir()
    (tmp_path / "callee.py").touch()
    run = Mock(return_value=json.dumps(complete_answer(callees=[{"filePath": "callee.py"}])))

    assert failing_test_callees(tmp_path, names, run) == ([["callee.py", None]], [])
    run.assert_called_once_with(["codegraph", "callees", "test_y", "-p", str(tmp_path), "-j", "-l", "10000"])


@pytest.mark.parametrize("answer", [
    'ℹ Symbol "test_y" not found\n',
    json.dumps({"truncated": True}),
])
def test_paramnames_incomplete_query_names_each_case_once_in_order(tmp_path, answer):
    (tmp_path / ".codegraph").mkdir()
    run = Mock(return_value=answer)

    assert failing_test_callees(tmp_path, [
        "tests/x.py::test_y[first]", "tests/x.py::test_y[second]", "tests/x.py::test_y[first]",
    ], run) == ([], ["tests/x.py::test_y[first]", "tests/x.py::test_y[second]"])
    run.assert_called_once_with(["codegraph", "callees", "test_y", "-p", str(tmp_path), "-j", "-l", "10000"])

