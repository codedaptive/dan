# codechi:test zit
"""Contracts for carrying a withdrawn squash's fixes to its zone."""

import json
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import dan.landing.review.fixes as subject
import pytest
from dan.landing.review.closure import close_fixes
from dan.landing.review import closure as review_closure
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_ports  # noqa: F401


@pytest.fixture
def unit(ports, tmp_path, monkeypatch):
    team = SimpleNamespace(dir=tmp_path)
    save = Mock(side_effect=lambda path, record: ports.files.write_text(path, json.dumps(record)))
    find = Mock()
    update = Mock()
    monkeypatch.setattr(ports, "FindingsLock", lambda team: nullcontext())
    monkeypatch.setattr(ports, "save_record", save)
    monkeypatch.setattr(ports, "find_finding", find)
    monkeypatch.setattr(ports, "update_finding", update)
    return SimpleNamespace(team=team, path=tmp_path / "v55-fixes.json", save=save, find=find, update=update)


@pytest.mark.parametrize(
    "initial,change,expected,writes",
    [
        (
            {"change": ["f#1", "f#2"], "other": ["f#3"], "third": []},
            "change",
            {"zone/app": ["f#1", "f#2"], "other": ["f#3"], "third": []},
            1,
        ),
        (
            {"change": ["f#2", "f#3", "f#2"], "zone/app": ["f#1", "f#2"], "zone/web": ["g#1"]},
            "change",
            {"zone/app": ["f#1", "f#2", "f#3"], "zone/web": ["g#1"]},
            1,
        ),
        ({"other": ["f#3"]}, "missing", {"other": ["f#3"]}, 0),
    ],
)
def test_drop_fixes(ports, unit, initial, change, expected, writes):
    ports.files.write_text(unit.path, json.dumps(initial))
    subject.drop_fixes(ports, unit.team, change, "app")
    assert json.loads(ports.files.read_text(unit.path)) == expected
    assert unit.save.call_count == writes
    unit.find.assert_not_called()
    unit.update.assert_not_called()


@pytest.mark.parametrize("directory", [False, True])
def test_path_not_a_file_does_not_save(ports, unit, directory):
    if directory:
        ports.files.ensure_folder(unit.path)
    subject.drop_fixes(ports, unit.team, "change", "app")
    unit.save.assert_not_called()


def test_withdrawn_fixes_close_on_next_squash_publish(ports, unit, monkeypatch):
    ports.files.write_text(unit.path, json.dumps({"A": ["f#1"]}))
    unit.find.return_value = {"state": "open"}
    monkeypatch.setattr(ports, "now", Mock(return_value="TIME"))
    subject.drop_fixes(ports, unit.team, "A", "app")
    unit.team.repo = unit.team.dir
    monkeypatch.setattr(ports, "git", Mock(return_value=SimpleNamespace(returncode=0)))
    subject.record_fixes(ports, unit.team, "B", [], "app", "squash")
    assert close_fixes(ports, unit.team, "B", "target") == ["f#1"]
    unit.find.assert_called_once_with(unit.team, "f#1")
    unit.update.assert_called_once_with(unit.team, "f#1", state="closed", fixed_by="B", closed="TIME")
    assert json.loads(ports.files.read_text(unit.path)) == {}


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, review_closure, 'FindingsLock', 'close_slow_followups', 'find_finding', 'git', 'load_slow_tests', 'now', 'save_record', 'update_finding')
    isolate(monkeypatch, subject, 'FindingsLock', 'find_finding', 'load_slow_tests', 'save_record')
