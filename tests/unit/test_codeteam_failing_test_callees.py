import json
import sys
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_failing_test_callees import failing_test_callees


def test_without_index_never_runs_codegraph(tmp_path):
    run = Mock()
    assert failing_test_callees(tmp_path, ["tests/test_a.py::test_one"], run) == []
    run.assert_not_called()


def test_targets_and_callees_are_relative_deduplicated_and_in_tree(tmp_path):
    (tmp_path / ".codegraph").mkdir()
    (tmp_path / "src").mkdir()
    (tmp_path / "src/a.py").touch()
    (tmp_path / "src/b.py").touch()
    run = Mock(return_value=json.dumps({"targets": [{"filePath": "src/a.py"}], "callees": [
        {"filePath": str(tmp_path / "src/b.py")}, {"filePath": "src/a.py"},
        {"filePath": "/usr/lib/external.py"}, {"filePath": "../outside.py"}]}))
    assert failing_test_callees(tmp_path, ["tests/test_a.py::Suite.test_one()"], run) == [
        ["src/a.py", None], ["src/b.py", None]]
    run.assert_called_once_with(["codegraph", "callees", "test_one", "-p", str(tmp_path), "-j", "-l", "200"])


def test_none_and_bad_json_are_ignored_per_test(tmp_path):
    (tmp_path / ".codegraph").mkdir()
    (tmp_path / "ok.py").touch()
    run = Mock(side_effect=[None, "not json", json.dumps({"targets": [], "callees": [{"filePath": "ok.py"}]})])
    assert failing_test_callees(tmp_path, ["a::test_a", "b::test_b", "c::test_c"], run) == [["ok.py", None]]
    assert [call.args[0][2] for call in run.call_args_list] == ["test_a", "test_b", "test_c"]


def test_repo_index_is_used_when_tree_has_no_index_and_only_existing_tree_files_count(tmp_path):
    repo = tmp_path / "repo"
    tree = repo / "worktree"
    (repo / ".codegraph").mkdir(parents=True)
    (tree / "src").mkdir(parents=True)
    (tree / "src/a.py").touch()
    (repo / "repo-only.py").touch()
    run = Mock(return_value=json.dumps({"targets": [{"filePath": "worktree/src/a.py"}], "callees": [
        {"filePath": str(tree / "src/a.py")}, {"filePath": "worktree/src/missing.py"},
        {"filePath": "repo-only.py"}]}))
    assert failing_test_callees(tree, ["tests/test_a.py::test_one"], run=run, repo=repo) == [["src/a.py", None]]
    run.assert_called_once_with(["codegraph", "callees", "test_one", "-p", str(repo), "-j", "-l", "200"])


def test_no_index_in_tree_or_repo_never_runs_codegraph(tmp_path):
    tree = tmp_path / "tree"
    repo = tmp_path / "repo"
    tree.mkdir()
    repo.mkdir()
    run = Mock()
    assert failing_test_callees(tree, ["tests/test_a.py::test_one"], run=run, repo=repo) == []
    run.assert_not_called()


def test_tree_index_takes_precedence_over_repo_index(tmp_path):
    tree = tmp_path / "tree"
    repo = tmp_path / "repo"
    (tree / ".codegraph").mkdir(parents=True)
    (repo / ".codegraph").mkdir(parents=True)
    (tree / "a.py").touch()
    run = Mock(return_value=json.dumps({"targets": [{"filePath": "a.py"}], "callees": []}))
    assert failing_test_callees(tree, ["test_one"], run=run, repo=repo) == [["a.py", None]]
    run.assert_called_once_with(["codegraph", "callees", "test_one", "-p", str(tree), "-j", "-l", "200"])


def test_repo_relative_path_is_kept_when_tree_has_it_and_dropped_when_not(tmp_path):
    tree = tmp_path / "tree"
    repo = tmp_path / "repo"
    (tree / "src").mkdir(parents=True)
    (repo / ".codegraph").mkdir(parents=True)
    (repo / "src").mkdir()
    (tree / "src/a.py").touch()
    (repo / "src/a.py").touch()
    (repo / "src/gone.py").touch()
    run = Mock(return_value=json.dumps({"targets": [{"filePath": "src/a.py"}],
                                        "callees": [{"filePath": str(repo / "src/gone.py")}]}))
    assert failing_test_callees(tree, ["test_one"], run=run, repo=repo) == [["src/a.py", None]]
    run.assert_called_once_with(["codegraph", "callees", "test_one", "-p", str(repo), "-j", "-l", "200"])


def test_missing_indexed_path_inside_tree_is_dropped(tmp_path):
    (tmp_path / ".codegraph").mkdir()
    run = Mock(return_value=json.dumps({"targets": [{"filePath": "missing.py"}], "callees": []}))
    assert failing_test_callees(tmp_path, ["test_one"], run=run) == []
