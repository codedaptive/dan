"""Patrol instructions follow the team's branch-flow version."""
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2 import patrol, scheduler  # noqa: E402


V54_TEXT = (
    "PATROL (codeteam, riding along): act on each line. IDLE WITH WORK or ASLEEP WITH WORK: send that lane "
    "its next queued request. DEAD LEAD: tell the lane its lead is gone and to start a new one from the lead's "
    "worktree and the order. SERIAL: tell the lane which queued requests touch different files and can run as "
    "parallel leads. BRANCHES: find whose they are; finished work's branches go (here and on GitHub), live "
    "work's get pushed. Lines: "
)
V55_TEXT = (
    "PATROL (codeteam, riding along): act on each line. IDLE WITH WORK or ASLEEP WITH WORK: send that lane "
    "its next queued request. DEAD LEAD: tell the lane its lead is gone and to start a new one from the lead's "
    "worktree and the order. SERIAL: tell the lane which queued requests touch different files and can run as "
    "parallel leads. BRANCHES: find whose they are; finished work's branches go (here and on GitHub); live "
    "work's are copied hourly to refs/backup/* on GitHub, never pushed to its branches. Lines: "
)
LEGACY_MANIFESTS = [{}, {"land": {}}, {"land": {"v55": False}}, {"land": {"v55": "true"}}]


def test_patrol_text_v54_constant_is_unchanged():
    assert patrol.TEXT == V54_TEXT


@pytest.mark.parametrize("manifest", LEGACY_MANIFESTS)
def test_patrol_text_v54_returns_original_constant(manifest):
    from codeteam2.patrol_text import patrol_text

    assert patrol_text(SimpleNamespace(m=manifest)) is patrol.TEXT
    assert patrol_text(SimpleNamespace(m=manifest)) == V54_TEXT


def test_patrol_text_v55_describes_backup_refs():
    from codeteam2.patrol_text import patrol_text

    text = patrol_text(SimpleNamespace(m={"land": {"v55": True}}))
    assert text == V55_TEXT
    assert "get pushed" not in text


@pytest.mark.parametrize("manifest,expected", [({"land": {"v55": True}}, V55_TEXT),
                                              *[(m, V54_TEXT) for m in LEGACY_MANIFESTS]])
def test_patrol_text_runtime_rides_with_versioned_instructions(tmp_path, monkeypatch, manifest, expected):
    sent = []
    rt = object.__new__(scheduler.Runtime)
    rt.team = SimpleNamespace(patrol_min=30, dir=tmp_path, product="test",
                              t=SimpleNamespace(m=manifest, orc_name=lambda: "Orc-Test"))
    rt.store = SimpleNamespace(add=lambda *args, **kwargs: sent.append((args, kwargs)))
    rt.log = lambda *args: None
    monkeypatch.setattr(scheduler.patrol_mod, "findings", lambda *args: ["BRANCHES: 1 here"])
    monkeypatch.setattr(scheduler.patrol_mod, "record", lambda *args: ["BRANCHES: 1 here"])

    rt.patrol({}, {}, 7200)

    assert sent == [(('general', 'codeteam', 'REQUEST', 'Orc-Test', 'orc',
                      expected + 'BRANCHES: 1 here'), {'ride': True})]
