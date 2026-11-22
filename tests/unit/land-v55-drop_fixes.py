"""Unit contracts for dropping a withdrawn squash's fixes entry."""
import importlib
import json
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_drop_fixes")


@pytest.fixture
def unit(tmp_path, monkeypatch):
    team = SimpleNamespace(dir=tmp_path)
    events = []
    read_text = Path.read_text

    @contextmanager
    def findings_lock(locked_team):
        events.append(("enter", locked_team))
        try:
            yield
        finally:
            events.append(("exit", locked_team))

    def record_read(path, *args, **kwargs):
        events.append(("read", path))
        return read_text(path, *args, **kwargs)

    save = Mock(side_effect=lambda path, record: events.append(("save", path, record)))
    find = Mock()
    update = Mock()
    monkeypatch.setattr(cl, "FindingsLock", findings_lock)
    monkeypatch.setattr(cl, "save_record", save)
    monkeypatch.setattr(cl, "find_finding", find)
    monkeypatch.setattr(cl, "update_finding", update)
    monkeypatch.setattr(Path, "read_text", record_read)
    yield SimpleNamespace(team=team, path=tmp_path / "v55-fixes.json", events=events, save=save)
    find.assert_not_called()
    update.assert_not_called()


def test_present_entry_removed_under_lock_preserving_other_entries(unit):
    unit.path.write_text(json.dumps({"change": ["f#1", "f#2"], "other": ["f#3"], "third": []}))

    assert cl.drop_fixes(unit.team, "change") is None

    assert unit.events == [
        ("enter", unit.team),
        ("read", unit.path),
        ("save", unit.path, {"other": ["f#3"], "third": []}),
        ("exit", unit.team),
    ]
    unit.save.assert_called_once_with(unit.path, {"other": ["f#3"], "third": []})


def test_absent_entry_does_not_save(unit):
    unit.path.write_text(json.dumps({"other": ["f#3"]}))

    assert cl.drop_fixes(unit.team, "missing") is None

    assert unit.events == [("enter", unit.team), ("read", unit.path), ("exit", unit.team)]
    unit.save.assert_not_called()


@pytest.mark.parametrize("directory", [False, True])
def test_path_not_a_file_does_not_lock_or_save(unit, directory):
    if directory:
        unit.path.mkdir()

    assert cl.drop_fixes(unit.team, "change") is None

    assert unit.events == []
    unit.save.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
