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
    run = Mock(return_value=json.dumps({"targets": [{"filePath": "src/a.py"}], "callees": [
        {"filePath": str(tmp_path / "src/b.py")}, {"filePath": "src/a.py"},
        {"filePath": "/usr/lib/external.py"}, {"filePath": "../outside.py"}]}))
    assert failing_test_callees(tmp_path, ["tests/test_a.py::Suite.test_one()"], run) == [
        ["src/a.py", None], ["src/b.py", None]]
    run.assert_called_once_with(["codegraph", "callees", "test_one", "-p", str(tmp_path), "-j", "-l", "200"])


def test_none_and_bad_json_are_ignored_per_test(tmp_path):
    (tmp_path / ".codegraph").mkdir()
    run = Mock(side_effect=[None, "not json", json.dumps({"targets": [], "callees": [{"filePath": "ok.py"}]})])
    assert failing_test_callees(tmp_path, ["a::test_a", "b::test_b", "c::test_c"], run) == [["ok.py", None]]
    assert [call.args[0][2] for call in run.call_args_list] == ["test_a", "test_b", "test_c"]
