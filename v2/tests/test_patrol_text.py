"""Patrol instructions follow the team's branch-flow version."""
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2 import patrol, scheduler  # noqa: E402


LEGACY_MANIFESTS = [{}, {"land": {}}, {"land": {"v55": False}}, {"land": {"v55": "true"}}]


@pytest.mark.parametrize("manifest", LEGACY_MANIFESTS)
def test_patrol_text_v54_returns_original_constant(manifest):
    from codeteam2.patrol_text import patrol_text

    assert patrol_text(SimpleNamespace(m=manifest)) is patrol.TEXT


@pytest.mark.parametrize("manifest", [{}, {"land": {"v55": True}}], ids=["v54", "v55"])
@pytest.mark.parametrize("label,action", [
    ("IDLE WITH WORK or ASLEEP WITH WORK", ("send that lane its next queued request",)),
    ("DEAD LEAD", ("records", "new", "folder", "order")),
    ("BLOCKED LEAD", ("job", "helper", "no new lead", "folder")),
    ("LEAD IN RETRY WAIT", ("retry", "no new lead", "folder")),
    ("QUIET LEAD", ("no new lead", "folder")),
    ("HANDED BACK LEAD", ("lead finished", "lane takes up its hand-back")),
    ("LEAD NOT FOUND", ("ask the lane", "lead still runs")),
    ("SERIAL", ("tell the lane to start a lead now for every queued request",)),
    ("BRANCHES", ("find whose they are; finished work's branches go (here and on GitHub)",)),
])
def test_patrol_text_finding_routing_tokens(manifest, label, action):
    from codeteam2.patrol_text import patrol_text

    text = patrol_text(SimpleNamespace(m=manifest))
    assert f"{label}:" in text
    section = text.split(f"{label}:", 1)[1].split(". ", 1)[0]
    for token in action:
        assert token in section
    if label == "SERIAL":
        assert "different files" not in section
        assert "parallel leads" not in section
    if label in ("DEAD LEAD", "BLOCKED LEAD", "LEAD IN RETRY WAIT", "QUIET LEAD", "HANDED BACK LEAD", "LEAD NOT FOUND"):
        assert any(w in label for w in patrol.WAKES) == (label == "DEAD LEAD")


@pytest.mark.parametrize("manifest,present,absent", [
    ({"land": {"v55": True}}, "refs/backup/*", "get pushed"),
    *[(m, "get pushed", "refs/backup/*") for m in LEGACY_MANIFESTS],
])
def test_patrol_text_runtime_rides_with_versioned_instructions(tmp_path, monkeypatch, manifest, present, absent):
    sent = []
    rt = object.__new__(scheduler.Runtime)
    rt.team = SimpleNamespace(patrol_min=30, dir=tmp_path, product="test",
                              t=SimpleNamespace(m={**manifest, "seats": {"orchestrator": "Orc-Test"}}))
    rt.store = SimpleNamespace(add=lambda *args, **kwargs: sent.append((args, kwargs)))
    rt.log = lambda *args: None
    monkeypatch.setattr(scheduler.runtime_patrol.patrol_mod, "findings", lambda *args: ["BRANCHES: 1 here"])
    monkeypatch.setattr(scheduler.runtime_patrol.patrol_mod, "record", lambda *args: ["BRANCHES: 1 here"])

    rt.patrol({}, {}, 7200)

    assert len(sent) == 1
    args, kwargs = sent[0]
    assert len(args) == 6
    assert args[:5] == ('general', 'codeteam', 'REQUEST', 'Orc-Test', 'orc')
    assert kwargs == {'ride': True}
    assert present in args[5]
    assert absent not in args[5]
    if manifest == {"land": {"v55": True}}:
        assert "never pushed to its branches" in args[5]
        assert "pushed to its branches" not in args[5].replace("never pushed to its branches", "")
    assert 'BRANCHES: 1 here' in args[5]
