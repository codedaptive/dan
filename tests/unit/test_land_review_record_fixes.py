# codechi:test zit
"""Fix-list record contracts."""

import json
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import dan.landing.review.fixes as subject
import pytest
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_ports  # noqa: F401


@pytest.fixture
def pending(ports, tmp_path, monkeypatch):
    save = Mock(side_effect=lambda path, record: ports.files.write_text(path, json.dumps(record)))
    lock = Mock(side_effect=lambda team: nullcontext())
    monkeypatch.setattr(ports, "FindingsLock", lock)
    monkeypatch.setattr(ports, "save_record", save)
    return SimpleNamespace(team=SimpleNamespace(dir=tmp_path), path=tmp_path / "v55-fixes.json", save=save, lock=lock)


@pytest.mark.parametrize(
    "initial,fixes,expected,writes,locks",
    [
        (
            {"zone/app": ["f#1", "f#2"], "other": ["g#1"]},
            ["f#2", "f#3", "f#3"],
            {"change": ["f#1", "f#2", "f#3"], "commit/new": ["f#1", "f#2", "f#3"], "other": ["g#1"]},
            1,
            1,
        ),
        (
            {"zone/app": ["f#1", "slow#2"], "zone/web": ["g#1"]},
            [],
            {"change": ["f#1", "slow#2"], "commit/new": ["f#1", "slow#2"], "zone/web": ["g#1"]},
            1,
            1,
        ),
        (
            {"change": ["f#1", "f#2"], "other": ["g#1"]},
            ["f#2", "f#3", "f#1", "f#3"],
            {"change": ["f#1", "f#2", "f#3"], "commit/new": ["f#1", "f#2", "f#3"], "other": ["g#1"]},
            1,
            1,
        ),
        ({"other": ["g#1"]}, [], {"other": ["g#1"]}, 0, 1),
        (
            {"change": ["f#1"], "commit/old": ["f#1"]},
            [],
            {"change": ["f#1"], "commit/old": ["f#1"], "commit/new": ["f#1"]},
            1,
            1,
        ),
        pytest.param(
            {"change": ["f#1"]},
            ["f#2"],
            {"change": ["f#1", "f#2"], "commit/new": ["f#2"]},
            1,
            1,
            id="legacy-id-not-copied",
        ),
        (None, [], None, 0, 0),
    ],
)
def test_record_fixes(ports, pending, initial, fixes, expected, writes, locks):
    if initial is not None:
        ports.files.write_text(pending.path, json.dumps(initial))
    subject.record_fixes(ports, pending.team, "change", fixes, "app", "new")
    if expected is None:
        assert not ports.files.exists(pending.path)
    else:
        assert json.loads(ports.files.read_text(pending.path)) == expected
    assert pending.save.call_count == writes
    assert pending.lock.call_count == locks


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, subject, 'FindingsLock', 'find_finding', 'load_slow_tests', 'save_record')
