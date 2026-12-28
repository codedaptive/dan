# codechi:test rit
"""Patrol instructions use the same backup wording for every team."""
from types import SimpleNamespace

import pytest
from dan.model.patrol import WAKES
from dan.scheduler import runtime_patrol

from loop_support import make_runtime

LEGACY_MANIFESTS = [{}, {"land": {}}, {"land": {"v55": False}}, {"land": {"v55": "true"}}]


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
    ("REBASED", ("a request the join moved 3 or more times", "ask its lane why it keeps moving", "whether to land it now")),
    ("OLD LEAD", ("a lead started over 4 h ago", "ask its lane whether it is stuck", "whether to split its request")),
    ("BRANCHES", ("find whose they are; finished work's branches go (here and on gh)",)),
])
def test_patrol_text_finding_routing_tokens(manifest, label, action):
    from dan.model.patrol_text import patrol_text

    text = patrol_text("gh")
    assert f"{label}:" in text
    section = text.split(f"{label}:", 1)[1].split(". ", 1)[0]
    for token in action:
        assert token in section
    if label == "SERIAL":
        assert "different files" not in section
        assert "parallel leads" not in section
    if label in ("DEAD LEAD", "BLOCKED LEAD", "LEAD IN RETRY WAIT", "QUIET LEAD", "HANDED BACK LEAD", "LEAD NOT FOUND"):
        assert any(w in label for w in WAKES) == (label == "DEAD LEAD")


@pytest.mark.parametrize("heads,expected,forbidden", [
    pytest.param({}, "(here and on origin)", "GitHub", id="unset"),
    pytest.param({"heads_remote": "none"}, "(here)", "here and on", id="none"),
    pytest.param({"local_only": True, "heads_remote": "gh"}, "(here)", "here and on", id="local-only"),
    pytest.param({"heads_remote": "https://user:tok3n@example.com/o/r.git"},
                 "(here and on https://example.com/o/r.git)", "tok3n", id="url"),
])
@pytest.mark.parametrize("manifest", [{"land": {"v55": True}}, *LEGACY_MANIFESTS])
def test_patrol_text_runtime_rides_with_backup_instructions(tmp_path, monkeypatch, manifest, heads, expected, forbidden):
    sent = []
    rt = make_runtime(SimpleNamespace())
    rt.team = SimpleNamespace(patrol_min=30, dir=tmp_path, product="test",
                              data=SimpleNamespace(manifest={**manifest, **heads, "seats": {"orchestrator": "Orc-Test"}}))
    rt.store = SimpleNamespace(add=lambda *args, **kwargs: sent.append((args, kwargs)))
    rt.log = lambda *args: None
    monkeypatch.setattr(runtime_patrol, "findings", lambda *args: ["BRANCHES: 1 here"])
    monkeypatch.setattr(runtime_patrol, "record", lambda *args: ["BRANCHES: 1 here"])

    rt.patrol({}, {}, 7200)

    assert len(sent) == 1
    args, kwargs = sent[0]
    assert len(args) == 6
    assert args[:5] == ('general', 'ccdan', 'REQUEST', 'Orc-Test', 'orc')
    assert kwargs == {'ride': True}
    assert "refs/backup/*" in args[5]
    assert "get pushed" not in args[5]
    assert "never pushed to its branches" in args[5]
    assert "pushed to its branches" not in args[5].replace("never pushed to its branches", "")
    assert 'BRANCHES: 1 here' in args[5]
    assert expected in args[5].split("BRANCHES:", 1)[1].split("Lines:", 1)[0]
    assert forbidden not in args[5]
