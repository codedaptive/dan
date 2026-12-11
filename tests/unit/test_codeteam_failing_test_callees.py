import json
from unittest.mock import Mock

import pytest

from codeteam_failing_test_callees import failing_test_callees


@pytest.fixture
def ccting(tmp_path, monkeypatch):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    tool = bin_dir / "ccting"
    tool.write_text("#!/bin/sh\nexit 0\n")
    tool.chmod(0o755)
    monkeypatch.setenv("PATH", str(bin_dir))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    return tool


def complete_answer(targets=(), callees=(), folder=None):
    targets = [{"filePath": path} for path in targets]
    callees = [{"filePath": path} for path in callees]
    answer = {"symbol": "test_one", "targets": targets, "definitions": [
        {"definition": {"filePath": "tests/test_a.py"}, "callees": callees,
         "total": len(callees), "limit": 10000, "truncated": False}],
        "callees": callees, "total": len(callees), "limit": 10000, "truncated": False}
    if folder is not None:
        answer["indexState"] = [{"folder": str(folder), "revision": "abc", "writes": 1}]
    return answer


@pytest.mark.parametrize("targets,callees,frames", [
    (["src/a.py"], ["src/b.py", "src/a.py", "/usr/lib/external.py", "../outside.py"],
     [["src/a.py", None], ["src/b.py", None]]),
    (["src/missing.py"], [], []),
], ids=["dedupe-and-filter", "missing-target"])
def test_failing_test_callees_paths(tmp_path, ccting, finished, targets, callees, frames):
    tree = tmp_path / "tree"
    (tree / "src").mkdir(parents=True)
    (tree / "src/a.py").touch()
    (tree / "src/b.py").touch()
    run = Mock(return_value=finished(stdout=json.dumps(complete_answer(targets, callees, tree))))
    assert failing_test_callees(tree, ["tests/test_a.py::Suite.test_one()"], run) == (frames, [])
    run.assert_called_once_with([str(ccting), "callees", "test_one", "-p", str(tree), "-j", "-l", "10000"])


@pytest.mark.parametrize("state,roots,frames", [
    ("tree", ["tree", "tree"], [["src/a.py", None]]),
    ("repo", ["tree", "repo", "repo"], [["src/a.py", None]]),
    ("neither", ["tree", "repo"], []),
    ("no-repo", ["tree"], []),
    ("ancestor", ["tree", "tree"], [["src/a.py", None]]),
])
def test_failing_test_callees_index_roots(tmp_path, ccting, finished, state, roots, frames):
    repo = tmp_path / "repo"
    tree = repo / "worktree"
    (tree / "src").mkdir(parents=True)
    (tree / "src/a.py").touch()
    (repo / "repo-only.py").touch()
    calls = []

    def run(cmd):
        calls.append(cmd)
        root = cmd[4]
        if state in ("neither", "no-repo") or (state == "repo" and root == str(tree)):
            return finished(1, "", f"✗ CodeGraph not initialized in {root}\n")
        folder = repo if state in ("repo", "ancestor") else tree
        path = "worktree/src/a.py" if folder == repo else "src/a.py"
        return finished(stdout=json.dumps(complete_answer([path], ["repo-only.py"], folder)))

    tests = ["tests/x.py::test_one", "tests/x.py::test_two"]
    assert failing_test_callees(tree, tests, run, repo=None if state == "no-repo" else repo) == (frames, [])
    symbols = ["test_one"] if state == "no-repo" else (
        ["test_one", "test_one", "test_two"] if state == "repo" else
        ["test_one", "test_one"] if state == "neither" else ["test_one", "test_two"])
    assert calls == [[str(ccting), "callees", symbol, "-p", str(tree if root == "tree" else repo), "-j", "-l", "10000"]
                     for symbol, root in zip(symbols, roots)]


def test_failing_test_callees_missing_tool(tmp_path, monkeypatch):
    (tmp_path / ".codegraph").mkdir()
    monkeypatch.setenv("PATH", str(tmp_path / "empty-bin"))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    run = Mock(return_value=None)
    assert failing_test_callees(tmp_path, ["test_one"], run) == ([], [])
    run.assert_not_called()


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
def test_failing_test_callees_symbols(tmp_path, ccting, finished, names):
    (tmp_path / "callee.py").touch()
    run = Mock(return_value=finished(stdout=json.dumps(complete_answer(callees=["callee.py"], folder=tmp_path))))
    assert failing_test_callees(tmp_path, names, run) == ([["callee.py", None]], [])
    run.assert_called_once_with([str(ccting), "callees", "test_y", "-p", str(tmp_path), "-j", "-l", "10000"])


@pytest.mark.parametrize("bad", ["truncated", "not-found", "bad-json", "none", "nonzero"])
def test_failing_test_callees_incomplete(tmp_path, ccting, finished, bad):
    (tmp_path / "partial.py").touch()
    (tmp_path / "ok.py").touch()
    partial = complete_answer(["partial.py"], ["partial.py"], tmp_path)
    partial["truncated"] = True
    answers = {
        "truncated": finished(stdout=json.dumps(partial)),
        "not-found": finished(stdout=json.dumps({"message": 'ℹ Symbol "test_y" not found in the index',
                                                "indexState": [{"folder": str(tmp_path)}]})),
        "bad-json": finished(stdout="not json"),
        "none": None,
        "nonzero": finished(2, "", "query failed"),
    }
    run = Mock(side_effect=[answers[bad], finished(stdout=json.dumps(complete_answer(callees=["ok.py"], folder=tmp_path)))])
    tests = ["tests/x.py::test_y[first]", "tests/x.py::test_y[second]", "tests/x.py::test_y[first]", "test_good"]
    assert failing_test_callees(tmp_path, tests, run) == (
        [["ok.py", None]], ["tests/x.py::test_y[first]", "tests/x.py::test_y[second]"])
    assert run.call_args_list == [
        (([str(ccting), "callees", symbol, "-p", str(tmp_path), "-j", "-l", "10000"],), {})
        for symbol in ("test_y", "test_good")]
