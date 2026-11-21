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

    text = patrol_text(SimpleNamespace(m=manifest))
    assert text is patrol.TEXT
    assert "get pushed" in text
    assert "refs/backup/*" not in text


@pytest.mark.parametrize("manifest", [{}, {"land": {"v55": True}}], ids=["v54", "v55"])
@pytest.mark.parametrize("token", ["IDLE WITH WORK", "ASLEEP WITH WORK", "DEAD LEAD", "SERIAL", "BRANCHES"])
def test_patrol_text_finding_routing_tokens(manifest, token):
    from codeteam2.patrol_text import patrol_text

    assert token in patrol_text(SimpleNamespace(m=manifest))


def test_patrol_text_v55_describes_backup_refs():
    from codeteam2.patrol_text import patrol_text

    text = patrol_text(SimpleNamespace(m={"land": {"v55": True}}))
    assert "refs/backup/*" in text
    assert "never pushed to its branches" in text
    assert "pushed to its branches" not in text.replace("never pushed to its branches", "")
    assert "get pushed" not in text


@pytest.mark.parametrize("manifest,present,absent", [
    ({"land": {"v55": True}}, "refs/backup/*", "get pushed"),
    *[(m, "get pushed", "refs/backup/*") for m in LEGACY_MANIFESTS],
])
def test_patrol_text_runtime_rides_with_versioned_instructions(tmp_path, monkeypatch, manifest, present, absent):
    sent = []
    rt = object.__new__(scheduler.Runtime)
    rt.team = SimpleNamespace(patrol_min=30, dir=tmp_path, product="test",
                              t=SimpleNamespace(m=manifest, orc_name=lambda: "Orc-Test"))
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
