"""Fix-list record contracts."""
import copy
import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_record_fixes", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def pending(monkeypatch):
    data = SimpleNamespace(locked=False, saves=[], reads=[])
    data.path = Mock()
    directory = MagicMock()
    directory.__truediv__.return_value = data.path
    data.team = SimpleNamespace(dir=directory)

    class Lock:
        def __init__(self, team):
            data.lock_team = team

        def __enter__(self):
            data.locked = True

        def __exit__(self, *args):
            data.locked = False

    def save(path, record):
        data.saves.append((path, copy.deepcopy(record), data.locked))

    monkeypatch.setattr(cl, "FindingsLock", Lock)
    monkeypatch.setattr(cl, "save_record", Mock(side_effect=save))
    return data


def test_missing_file_is_created(pending):
    pending.path.is_file.return_value = False
    cl.record_fixes(pending.team, "change", ["f#1"])
    pending.team.dir.__truediv__.assert_called_once_with("v55-fixes.json")
    assert pending.lock_team is pending.team
    assert pending.saves == [(pending.path, {"change": ["f#1"]}, True)]
    pending.path.read_text.assert_not_called()


def test_append_preserves_order_and_deduplicates(pending):
    pending.path.is_file.return_value = True

    def read():
        pending.reads.append(pending.locked)
        return json.dumps({"change": ["f#1", "f#2"], "other": ["g#1"]})

    pending.path.read_text.side_effect = read
    cl.record_fixes(pending.team, "change", ["f#2", "f#3", "f#1", "f#3"])
    pending.team.dir.__truediv__.assert_called_once_with("v55-fixes.json")
    assert pending.lock_team is pending.team
    assert pending.reads == [True]
    assert pending.saves == [(pending.path, {"change": ["f#1", "f#2", "f#3"], "other": ["g#1"]}, True)]


def test_empty_fixes_do_not_write(tmp_path, monkeypatch):
    save = Mock()
    monkeypatch.setattr(cl, "save_record", save)
    cl.record_fixes(SimpleNamespace(dir=tmp_path), "change", [])
    save.assert_not_called()
    assert not (tmp_path / "v55-fixes.json").exists()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
