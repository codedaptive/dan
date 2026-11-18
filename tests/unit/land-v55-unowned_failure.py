"""Attribution to changed functions on the failure's path."""
import importlib.machinery
import importlib.util
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_unowned_failure", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.dict("os.environ", {"SSH_AUTH_SOCK": "/tmp/test-agent.sock"}), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def tmp_path():
    return Path("/virtual/folder")


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "exists", lambda self: True)
    monkeypatch.setattr(Path, "is_symlink", lambda self: False)
    monkeypatch.setattr(cl.os.path, "lexists", Mock(return_value=True))
    monkeypatch.setattr(cl, "index_root", Mock(return_value=tmp_path), raising=False)
    monkeypatch.setattr(cl.shutil, "which", lambda name: "/fake/codegraph")
    rec = {"base": "BASE", "batch": [
        {"change_id": "A", "commit": "CA", "changed": ["app/a.py"]},
        {"change_id": "B", "commit": "CB", "changed": ["lib/b.py"]},
        {"change_id": "C", "commit": "CC", "changed": ["lib/b.py"]}]}
    ranges = {"tests/test.py": [("test_x", 1, 20)], "app/a.py": [("first", 1, 9), ("run", 10, 30)], "lib/b.py": [("work", 1, 40)]}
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
    return SimpleNamespace(repo=tmp_path / "repo", zones={}, notify=Mock(), c=lambda role, default: "orc-session"), tmp_path, rec


def test_frame_function_overlaps_member_hunk(setup):
    team, folder, rec = setup
    assert cl.unowned_failure(team, folder, rec, "tests/test.py:3 failed app/a.py:12") == ["A"]


def test_callee_function_overlaps_member_hunk(setup):
    team, folder, rec = setup
    cl.failing_test_callees.return_value = [("lib/b.py", 2)]
    assert cl.unowned_failure(team, folder, rec, "tests/test.py:3 failed") == ["B", "C"]


@pytest.mark.parametrize(("owner", "address", "shown"), [("outside", "Coord-outside", "outside"), (None, "orc-session", "orc")])
def test_no_hunk_on_path_returns_empty_and_requests_fix_forward(setup, owner, address, shown, capsys):
    team, folder, rec = setup
    cl.owning_zone.return_value = owner
    assert cl.unowned_failure(team, folder, rec, "tests/test.py:3 failed app/a.py:2") == []
    assert team.notify.call_count == 1
    recipient, kind, text = team.notify.call_args.args
    assert (recipient, kind) == (address, "REQUEST")
    assert "tests/test.py:3" in text and "no" in text and "squash" in text and "path" in text
    assert "fixed forward" in text and "next squash" in text
    assert f"no squash in the batch lies on tests/test.py:3's path: back to zone/{shown}" in capsys.readouterr().out


def test_multiple_frames_and_callees_return_batch_order(setup):
    team, folder, rec = setup
    rec["batch"].append({"change_id": "D", "commit": "CD", "changed": ["other.py"]})
    original_hunks = cl.squash_hunks.side_effect
    cl.squash_hunks.side_effect = lambda team, commit: {"other.py": [(1, 1)]} if commit == "CD" else original_hunks(team, commit)
    cl.failing_test_callees.return_value = [("lib/b.py", 3)]
    assert cl.unowned_failure(team, folder, rec, "tests/test.py:3 error app/a.py:12 lib/b.py:5") == ["A", "B", "C"]


@pytest.mark.parametrize("missing", ["index", "executable", "ranges", "callees"])
def test_no_codegraph_falls_back_to_frame_files(setup, missing, capsys, monkeypatch):
    team, folder, rec = setup
    if missing == "index":
        cl.os.path.lexists.return_value = False
        monkeypatch.setattr(Path, "exists", lambda self: False)
    elif missing == "executable":
        monkeypatch.setattr(cl.shutil, "which", lambda name: None)
    elif missing == "ranges":
        cl.function_ranges.return_value = None
        cl.function_ranges.side_effect = None
    else:
        cl.failing_test_callees.return_value = None
    assert cl.unowned_failure(team, folder, rec, "tests/test.py:3 error app/a.py:2") == ["A"]
    assert f"no CodeGraph index in {folder}: matched on the failure's stack frames alone" in capsys.readouterr().out


def test_hunk_starting_on_function_last_line_is_sent_back(setup):
    team, folder, rec = setup
    cl.squash_hunks.side_effect = lambda team, commit: {"app/a.py": [(30, 32)]} if commit == "CA" else {}
    assert cl.unowned_failure(team, folder, rec, "tests/test.py:3 failed app/a.py:12") == ["A"]


def test_hunk_ending_on_function_first_line_is_sent_back(setup):
    team, folder, rec = setup
    cl.squash_hunks.side_effect = lambda team, commit: {"app/a.py": [(8, 10)]} if commit == "CA" else {}
    assert cl.unowned_failure(team, folder, rec, "tests/test.py:3 failed app/a.py:12") == ["A"]


def test_hunk_ending_before_function_first_line_is_not_sent_back(setup):
    team, folder, rec = setup
    cl.squash_hunks.side_effect = lambda team, commit: {"app/a.py": [(8, 9)]} if commit == "CA" else {}
    assert cl.unowned_failure(team, folder, rec, "tests/test.py:3 failed app/a.py:12") == []


def test_hunk_starting_after_function_last_line_is_not_sent_back(setup):
    team, folder, rec = setup
    cl.squash_hunks.side_effect = lambda team, commit: {"app/a.py": [(31, 32)]} if commit == "CA" else {}
    assert cl.unowned_failure(team, folder, rec, "tests/test.py:3 failed app/a.py:12") == []


def test_frame_on_function_first_line_selects_function(setup):
    team, folder, rec = setup
    assert cl.unowned_failure(team, folder, rec, "tests/test.py:3 failed app/a.py:10") == ["A"]


def test_frame_on_function_last_line_selects_function(setup):
    team, folder, rec = setup
    assert cl.unowned_failure(team, folder, rec, "tests/test.py:3 failed app/a.py:30") == ["A"]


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


def test_path_ranges_without_either_index_skips_callees(setup, monkeypatch):
    team, folder, _ = setup
    cl.os.path.lexists.return_value = False
    monkeypatch.setattr(Path, "exists", lambda self: False)
    assert cl.unowned_failure.__globals__["_path_ranges"](team, folder, [("tests/test.py", 3)]) is None
    cl.failing_test_callees.assert_not_called()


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
    cl.os.path.lexists.assert_called_once_with(selected / ".codegraph")
    cl.failing_test_callees.assert_called_once_with(team, folder, "tests/test.py", 3)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
