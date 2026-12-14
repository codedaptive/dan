"""Fix-list record contracts."""
import importlib
import json
import sys
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_record_fixes")


@pytest.fixture
def pending(tmp_path, monkeypatch):
    save = Mock(side_effect=lambda path, record: path.write_text(json.dumps(record)))
    lock = Mock(side_effect=lambda team: nullcontext())
    monkeypatch.setattr(cl, "FindingsLock", lock)
    monkeypatch.setattr(cl, "save_record", save)
    return SimpleNamespace(team=SimpleNamespace(dir=tmp_path), path=tmp_path / "v55-fixes.json", save=save, lock=lock)


@pytest.mark.parametrize("initial,fixes,expected,writes,locks", [
    ({"zone/app": ["f#1", "f#2"], "other": ["g#1"]}, ["f#2", "f#3", "f#3"],
     {"change": ["f#1", "f#2", "f#3"], "commit/new": ["f#1", "f#2", "f#3"], "other": ["g#1"]}, 1, 1),
    ({"zone/app": ["f#1", "slow#2"], "zone/web": ["g#1"]}, [],
     {"change": ["f#1", "slow#2"], "commit/new": ["f#1", "slow#2"], "zone/web": ["g#1"]}, 1, 1),
    ({"change": ["f#1", "f#2"], "other": ["g#1"]}, ["f#2", "f#3", "f#1", "f#3"],
     {"change": ["f#1", "f#2", "f#3"], "commit/new": ["f#1", "f#2", "f#3"], "other": ["g#1"]}, 1, 1),
    ({"other": ["g#1"]}, [], {"other": ["g#1"]}, 0, 1),
    ({"change": ["f#1"], "commit/old": ["f#1"]}, [],
     {"change": ["f#1"], "commit/old": ["f#1"], "commit/new": ["f#1"]}, 1, 1),
    pytest.param({"change": ["f#1"]}, ["f#2"],
                 {"change": ["f#1", "f#2"], "commit/new": ["f#2"]}, 1, 1, id="legacy-id-not-copied"),
    (None, [], None, 0, 0),
])
def test_record_fixes(pending, initial, fixes, expected, writes, locks):
    if initial is not None:
        pending.path.write_text(json.dumps(initial))
    cl.record_fixes(pending.team, "change", fixes, "app", "new")
    if expected is None:
        assert not pending.path.exists()
    else:
        assert json.loads(pending.path.read_text()) == expected
    assert pending.save.call_count == writes
    assert pending.lock.call_count == locks


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
