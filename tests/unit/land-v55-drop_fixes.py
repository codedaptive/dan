"""Contracts for carrying a withdrawn squash's fixes to its zone."""
import importlib
import json
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_drop_fixes")


@pytest.fixture
def unit(tmp_path, monkeypatch):
    team = SimpleNamespace(dir=tmp_path)
    save = Mock(side_effect=lambda path, record: path.write_text(json.dumps(record)))
    find = Mock()
    update = Mock()
    monkeypatch.setattr(cl, "FindingsLock", lambda team: nullcontext())
    monkeypatch.setattr(cl, "save_record", save)
    monkeypatch.setattr(cl, "find_finding", find)
    monkeypatch.setattr(cl, "update_finding", update)
    return SimpleNamespace(team=team, path=tmp_path / "v55-fixes.json", save=save, find=find, update=update)


@pytest.mark.parametrize("initial,change,expected,writes", [
    ({"change": ["f#1", "f#2"], "other": ["f#3"], "third": []}, "change",
     {"zone/app": ["f#1", "f#2"], "other": ["f#3"], "third": []}, 1),
    ({"change": ["f#2", "f#3", "f#2"], "zone/app": ["f#1", "f#2"], "zone/web": ["g#1"]}, "change",
     {"zone/app": ["f#1", "f#2", "f#3"], "zone/web": ["g#1"]}, 1),
    ({"other": ["f#3"]}, "missing", {"other": ["f#3"]}, 0),
])
def test_drop_fixes(unit, initial, change, expected, writes):
    unit.path.write_text(json.dumps(initial))
    cl.drop_fixes(unit.team, change, "app")
    assert json.loads(unit.path.read_text()) == expected
    assert unit.save.call_count == writes
    unit.find.assert_not_called()
    unit.update.assert_not_called()


@pytest.mark.parametrize("directory", [False, True])
def test_path_not_a_file_does_not_save(unit, directory):
    if directory:
        unit.path.mkdir()
    cl.drop_fixes(unit.team, "change", "app")
    unit.save.assert_not_called()


def test_withdrawn_fixes_close_on_next_squash_publish(unit, monkeypatch):
    unit.path.write_text(json.dumps({"A": ["f#1"]}))
    unit.find.return_value = {"state": "open"}
    monkeypatch.setattr(cl, "now", Mock(return_value="TIME"))
    cl.drop_fixes(unit.team, "A", "app")
    unit.team.repo = unit.team.dir
    monkeypatch.setattr(cl, "git", Mock(return_value=SimpleNamespace(returncode=0)))
    cl.record_fixes(unit.team, "B", [], "app", "squash")
    assert cl.close_fixes(unit.team, "B", "target") == ["f#1"]
    unit.find.assert_called_once_with(unit.team, "f#1")
    unit.update.assert_called_once_with(unit.team, "f#1", state="closed", fixed_by="B", closed="TIME")
    assert json.loads(unit.path.read_text()) == {}


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
