"""Attribution to changed functions on the failure's path. CodeGraph's callees, complete or not, are
zone/tests/integration/test_land_v55_unowned_failure_callees.py's, through the real failing_test_callees."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import importlib
import json
import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_unowned_failure", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})

real_owning_zone = cl.owning_zone


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(cl.os.path, "lexists", Mock(return_value=True))
    monkeypatch.setattr(cl, "index_root", Mock(return_value=tmp_path), raising=False)
    monkeypatch.setattr(cl.shutil, "which", lambda name: "/fake/codegraph")
    rec = {"base": "BASE", "batch": [
        {"change_id": "A", "commit": "CA", "changed": ["app/a.py"]},
        {"change_id": "B", "commit": "CB", "changed": ["lib/b.py"]},
        {"change_id": "C", "commit": "CC", "changed": ["lib/b.py"]}]}
    ranges = {"tests/test.py": [("test_x", 1, 20)], "tests/test_train_b.py": [("test_train_b", 1, 20)], "app/a.py": [("first", 1, 9), ("run", 10, 30)], "lib/b.py": [("work", 1, 40)]}
    hunks = {"CA": {"app/a.py": [(25, 26)]}, "CB": {"lib/b.py": [(35, 35)]}, "CC": {"lib/b.py": [(39, 40)]}}
    monkeypatch.setattr(cl, "landing_members", lambda rec: rec["batch"])
    monkeypatch.setattr(cl, "function_ranges", Mock(side_effect=lambda team, folder, path, line: [
        (name, first, last) for name, first, last in ranges[path] if first <= line <= last
    ]), raising=False)
    monkeypatch.setattr(cl, "failing_test_callees", Mock(return_value=[]), raising=False)
    monkeypatch.setattr(cl, "squash_hunks", Mock(side_effect=lambda team, commit: hunks[commit]), raising=False)
    monkeypatch.setattr(cl, "owning_zone", Mock(return_value=None))
    monkeypatch.setattr(cl, "zone_coordinator", lambda team, zone: team.c("orchestrator", "orc") if zone == "orc" else f"Coord-{zone}")
    monkeypatch.setattr(cl, "reach", Mock(return_value=[]))
    return SimpleNamespace(repo=tmp_path, zones={}, notify=Mock(),
                           c=lambda key, default: "orc-session" if key == "orchestrator" else default), tmp_path, rec


@pytest.mark.parametrize("owner, map_lanes", [
    pytest.param("outside", None, id="specific-owner"),
    pytest.param(None, None, id="no-owner"),
    pytest.param("dots", {"data": ["test_data_a"], "training": ["test_train_b"], "testing": ["test_test_c"]},
                 id="tie-owner-orc"),
])
def test_no_hunk_on_path_returns_empty_and_files_nothing(setup, owner, map_lanes, monkeypatch):
    team, folder, rec = setup
    filing = Mock()
    monkeypatch.setattr(cl, "g7_fix_forward", filing, raising=False)
    if owner == "dots":
        team.zones = {"data": ["."], "training": ["."], "testing": ["."]}
        team.repo = MagicMock()
        team.repo.__truediv__.return_value.read_text.return_value = json.dumps({"lanes": map_lanes})
        team.c = lambda key, default: {"test_owners": "owners.json", "orchestrator": "orc-session"}.get(key, default)
        monkeypatch.setattr(cl, "owning_zone", real_owning_zone)
    else:
        cl.owning_zone.return_value = owner
    path = "tests/test_train_b.py" if owner == "dots" else "tests/test.py"
    assert cl.unowned_failure(team, folder, rec, f"{path}:3 failed app/a.py:2") == []
    filing.assert_not_called()


def test_multiple_frames_and_callees_return_batch_order(setup):
    team, folder, rec = setup
    rec["batch"].append({"change_id": "D", "commit": "CD", "changed": ["other.py"]})
    original_hunks = cl.squash_hunks.side_effect
    cl.squash_hunks.side_effect = lambda team, commit: {"other.py": [(1, 1)]} if commit == "CD" else original_hunks(team, commit)
    cl.failing_test_callees.return_value = [("lib/b.py", 3)]
    assert cl.unowned_failure(team, folder, rec, "tests/test.py:3 error app/a.py:12 lib/b.py:5") == ["A", "B", "C"]


@pytest.mark.parametrize("missing, dependent_only, expected", [
    pytest.param("index", False, ["A"], id="index"),
    pytest.param("executable", False, ["A"], id="executable"),
    pytest.param("ranges", False, ["A"], id="ranges"),
    pytest.param("index", True, [], id="frame-file-only-in-dependents"),
])
def test_no_codegraph_falls_back_to_frame_files(setup, missing, dependent_only, expected, capsys, monkeypatch):
    team, folder, rec = setup
    if missing == "index":
        cl.os.path.lexists.return_value = False
    elif missing == "executable":
        (folder / ".codegraph").mkdir()
        (folder / ".codegraph" / "codegraph.db").touch()
        monkeypatch.setattr(cl.os.path, "lexists", lambda path: Path(path).exists())
        monkeypatch.setattr(cl.shutil, "which", lambda name: None)
    else:
        cl.function_ranges.return_value = None
        cl.function_ranges.side_effect = None
    if dependent_only:
        cl.squash_hunks.side_effect = lambda team, commit: {"other.py": [(1, 1)]}
        monkeypatch.setattr(cl, "g7_fix_forward", Mock(), raising=False)
    assert cl.unowned_failure(team, folder, rec, "tests/test.py:3 error app/a.py:2") == expected
    reason = "codegraph not installed" if missing == "executable" else f"no CodeGraph index in {folder}"
    assert capsys.readouterr().out == f"{reason}: matched on the failure's stack frames alone\n"
    if missing == "index":
        cl.failing_test_callees.assert_not_called()


@pytest.mark.parametrize("hunk, expected", [
    pytest.param((30, 32), ["A"], id="starts-on-last-line"),
    pytest.param((8, 10), ["A"], id="ends-on-first-line"),
    pytest.param((8, 9), [], id="ends-before-first-line"),
    pytest.param((31, 32), [], id="starts-after-last-line"),
])
def test_hunk_function_boundaries(setup, hunk, expected, monkeypatch):
    team, folder, rec = setup
    filing = Mock()
    monkeypatch.setattr(cl, "g7_fix_forward", filing, raising=False)
    cl.squash_hunks.side_effect = lambda team, commit: {"app/a.py": [hunk]} if commit == "CA" else {}
    assert cl.unowned_failure(team, folder, rec, "tests/test.py:3 failed app/a.py:12") == expected
    filing.assert_not_called()


@pytest.mark.parametrize("line", [10, 12, 30], ids=["first-line", "inside", "last-line"])
def test_frame_in_changed_function_selects_its_member(setup, line):
    team, folder, rec = setup
    assert cl.unowned_failure(team, folder, rec, f"tests/test.py:3 failed app/a.py:{line}") == ["A"]


def test_callee_inner_range_excludes_outer_only_hunk(setup):
    team, folder, _ = setup
    cl.failing_test_callees.return_value = [("app/a.py", 3)]
    def ranges(team, folder, path, line=None):
        if path == "tests/test.py":
            return [("test_x", 1, 20)]
        if line is None:
            return [("outer", 1, 10), ("inner", 3, 4)]
        return [("inner", 3, 4)]
    cl.function_ranges.side_effect = ranges
    path_ranges = cl.unowned_failure.__globals__["_path_ranges"](team, folder, [("tests/test.py", 3)])
    assert path_ranges == {"tests/test.py": [(1, 20)], "app/a.py": [(3, 4)]}
    assert not cl.unowned_failure.__globals__["_overlaps"]({"app/a.py": [(8, 8)]}, path_ranges)


def test_outer_frame_after_inner_uses_outer_range_and_queries_each_point(setup):
    team, folder, _ = setup
    cl.failing_test_callees.return_value = [("app/a.py", 3)]
    def ranges(team, folder, path, line=None):
        if line is None:
            return [("outer", 1, 10), ("inner", 3, 4)]
        return [("outer", 1, 10)] if line == 8 else [("inner", 3, 4)]
    cl.function_ranges.side_effect = ranges
    path_ranges = cl.unowned_failure.__globals__["_path_ranges"](team, folder, [("app/a.py", 8)])
    assert path_ranges == {"app/a.py": [(1, 10), (3, 4)]}
    assert cl.function_ranges.call_args_list == [
        ((team, folder, "app/a.py", 8), {}),
        ((team, folder, "app/a.py", 3), {}),
    ]


def test_unavailable_second_point_returns_none(setup):
    team, folder, _ = setup
    cl.failing_test_callees.return_value = [("app/a.py", 3)]
    cl.function_ranges.side_effect = lambda team, folder, path, line: [("outer", 1, 10)] if line == 8 else None
    assert cl.unowned_failure.__globals__["_path_ranges"](team, folder, [("app/a.py", 8)]) is None


def test_path_ranges_with_folder_index_and_no_team(setup):
    _, folder, _ = setup
    result = cl.unowned_failure.__globals__["_path_ranges"](None, folder, [("tests/test.py", 3)])
    assert result == {"tests/test.py": [(1, 20)]}
    cl.failing_test_callees.assert_called_once_with(None, folder, "tests/test.py", 3)


def test_path_ranges_with_repo_index_when_folder_has_none(setup):
    team, folder, _ = setup
    cl.index_root.return_value = team.repo
    cl.failing_test_callees.return_value = [("lib/b.py", 2)]
    result = cl.unowned_failure.__globals__["_path_ranges"](team, folder, [("tests/test.py", 3)])
    assert result == {"tests/test.py": [(1, 20)], "lib/b.py": [(1, 40)]}
    cl.failing_test_callees.assert_called_once_with(team, folder, "tests/test.py", 3)


def test_repo_index_attributes_by_hunk_not_frame_file(setup, capsys):
    team, folder, rec = setup
    cl.index_root.return_value = team.repo
    cl.failing_test_callees.return_value = [("lib/b.py", 2)]
    assert cl.unowned_failure(team, folder, rec, "tests/test.py:3 error app/a.py:2") == ["B", "C"]
    assert "stack frames alone" not in capsys.readouterr().out


def test_path_ranges_without_cli_skips_callees_with_repo_index(setup, monkeypatch):
    team, folder, _ = setup
    cl.index_root.return_value = team.repo
    monkeypatch.setattr(cl.shutil, "which", lambda name: None)
    assert cl.unowned_failure.__globals__["_path_ranges"](team, folder, [("tests/test.py", 3)]) is None
    cl.failing_test_callees.assert_not_called()


def test_path_ranges_checks_selected_root_before_reading(setup):
    team, folder, _ = setup
    selected = Path("/virtual/selected")
    cl.index_root.return_value = selected
    result = cl.unowned_failure.__globals__["_path_ranges"](team, folder, [("tests/test.py", 3)])
    assert result == {"tests/test.py": [(1, 20)]}
    cl.index_root.assert_called_once_with(team, folder)
    cl.os.path.lexists.assert_called_once_with(selected / ".codegraph" / "codegraph.db")
    cl.failing_test_callees.assert_called_once_with(team, folder, "tests/test.py", 3)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
