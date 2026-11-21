import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from status_counts.session_name import session_name


@pytest.mark.parametrize("records, expected", [
    pytest.param([
        {"type": "custom-title", "customTitle": "Custom title"},
        {"type": "agent-name", "agentName": "Coord-first"},
        {"type": "agent-name", "agentName": "Coord-last"},
        {"type": "agent-name", "agentName": ""},
        {"type": "custom-title", "customTitle": "Later title"},
    ], "Coord-last", id="agent-precedence"),
    pytest.param([
        {"type": "custom-title", "customTitle": "First"},
        {"type": "custom-title", "customTitle": "Last"},
        {"type": "custom-title", "customTitle": ""},
        {"type": "agent-name", "agentName": ""},
    ], "Last", id="title-fallback"),
    pytest.param([{}, {"type": "agent-name", "agentName": ""}], None, id="missing"),
])
def test_session_name(records, expected):
    actual = session_name(records)
    if expected is None:
        assert actual is None
    else:
        assert actual == expected
