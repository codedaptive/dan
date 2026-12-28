# codechi:test rit
"""Patrol instructions use the same backup wording for every team."""
import pytest
from dan.model.patrol import WAKES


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
