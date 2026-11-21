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


@pytest.mark.parametrize("status", ["idle", "done", "working"])
def test_pending_clear_never_allows_typing(type_all, status):
    rt = Mock()
    rec = {"cleared_at": 1700000000.0, "cleared_for": 7}

    assert type_all.can_type(rt, "Kong", status, rec, False, 123.0) is False
    rt.between_turns.assert_not_called()


@pytest.mark.parametrize("status", ["idle", "done"])
def test_delivered_clear_allows_ready_status(type_all, status):
    rt = Mock()
    rec = {"cleared_at": None, "cleared_for": 7}

    assert type_all.can_type(rt, "Kong", status, rec, True, 123.0) is True
    rt.between_turns.assert_not_called()


def test_delivered_clear_checks_working_between_turns(type_all):
    rt = Mock()
    rt.between_turns.return_value = True
    rec = {"cleared_at": None, "cleared_for": 7}

    assert type_all.can_type(rt, "Kong", "working", rec, False, 123.0) is True
    rt.between_turns.assert_called_once_with("Kong", rec, 123.0)


@pytest.mark.parametrize("result", [False, True])
def test_working_passes_through_between_turns_result(type_all, result):
    rt = Mock()
    rt.between_turns.return_value = result

    assert type_all.can_type(rt, "Kong", "working", {"sid": "original"}, False, 123.0) is result
    rt.between_turns.assert_called_once_with("Kong", {"sid": "original"}, 123.0)


def test_idle_only_does_not_allow_working(type_all):
    rt = Mock()

    assert type_all.can_type(rt, "Kong", "working", {}, True, 123.0) is False
    rt.between_turns.assert_not_called()


@pytest.mark.parametrize("status", ["absent", "blocked"])
def test_other_statuses_do_not_allow_typing(type_all, status):
    rt = Mock()

    assert type_all.can_type(rt, "Kong", status, {}, False, 123.0) is False
    rt.between_turns.assert_not_called()


def test_between_turns_cannot_mutate_callers_record(type_all):
    def mutate(key, rec, now):
        rec["sid"] = "x"
        return True

    rt = Mock()
    rt.between_turns.side_effect = mutate
    rec = {"sid": "original", "cleared_at": None}

    assert type_all.can_type(rt, "Kong", "working", rec, False, 123.0) is True
    assert rec == {"sid": "original", "cleared_at": None}
    rt.between_turns.assert_called_once()
