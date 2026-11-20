import importlib.machinery
import importlib.util
from pathlib import Path
import sys
from unittest.mock import Mock

import pytest


@pytest.fixture
def type_all(monkeypatch):
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    monkeypatch.setattr(sys, "path", list(sys.path))
    path = Path(__file__).resolve().parents[2] / "bin" / "codeteam-type-all"
    loader = importlib.machinery.SourceFileLoader("codeteam_type_all", str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def test_pending_clear_does_not_check_between_turns(type_all):
    rt = Mock()
    rec = {"cleared_at": 1700000000.0, "cleared_for": 7}

    assert type_all.turn_ended(rt, "Kong", rec, 123.0) is False
    rt.between_turns.assert_not_called()


def test_delivered_clear_checks_between_turns(type_all):
    rt = Mock()
    rt.between_turns.return_value = True
    rec = {"cleared_at": None, "cleared_for": 7}

    assert type_all.turn_ended(rt, "Kong", rec, 123.0) is True
    rt.between_turns.assert_called_once_with("Kong", rec, 123.0)


@pytest.mark.parametrize("result", [False, True])
def test_no_clear_keys_passes_through_between_turns_result(type_all, result):
    rt = Mock()
    rt.between_turns.return_value = result

    assert type_all.turn_ended(rt, "Kong", {"sid": "original"}, 123.0) is result
    rt.between_turns.assert_called_once_with("Kong", {"sid": "original"}, 123.0)


def test_between_turns_cannot_mutate_callers_record(type_all):
    def mutate(key, rec, now):
        rec["sid"] = "x"
        return True

    rt = Mock()
    rt.between_turns.side_effect = mutate
    rec = {"sid": "original", "cleared_at": None}

    assert type_all.turn_ended(rt, "Kong", rec, 123.0) is True
    assert rec == {"sid": "original", "cleared_at": None}
    rt.between_turns.assert_called_once()
