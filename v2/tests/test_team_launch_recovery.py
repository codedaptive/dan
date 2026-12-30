# codechi:test zut
from pathlib import Path

import pytest


@pytest.mark.parametrize("handoff", [None, Path("/example/ledger/handoff.md")], ids=["no-handoff", "legacy-handoff"])
def test_cold_start_recovery_renderer(handoff):
    from dan.team.team_cold_start_recovery import cold_start_recovery

    text = cold_start_recovery("synthetic-team", "synthetic-seat", handoff=handoff)
    lower = text.lower()
    assert "synthetic-team" in text and "synthetic-seat" in text
    assert "role" in lower and ("mission" in lower or "milestone" in lower)
    assert "journal" in lower and "handoff" in lower and "fact" in lower
    assert "transcript" in lower and "same" in lower
    assert lower.index("journal") < lower.index("transcript")
    assert "hold" in lower and "first message" in lower
    assert "instruction" in lower and "record" in lower
    assert "complet" in lower and "repeat" in lower
    assert "reports/handoff.md" not in text
    if handoff is None:
        assert "no earlier handoff" in lower
    else:
        assert "earlier handoff" in lower and str(handoff) in text
        assert "no earlier handoff" not in lower
