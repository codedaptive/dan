import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from status_counts.session_name import session_name


def test_last_nonempty_agent_name_takes_precedence_over_custom_title():
    records = [
        {"type": "custom-title", "customTitle": "Custom title"},
        {"type": "agent-name", "agentName": "Coord-first"},
        {"type": "agent-name", "agentName": "Coord-last"},
        {"type": "agent-name", "agentName": ""},
        {"type": "custom-title", "customTitle": "Later title"},
    ]
    assert session_name(records) == "Coord-last"


def test_last_nonempty_custom_title_is_fallback():
    records = [
        {"type": "custom-title", "customTitle": "First"},
        {"type": "custom-title", "customTitle": "Last"},
        {"type": "custom-title", "customTitle": ""},
        {"type": "agent-name", "agentName": ""},
    ]
    assert session_name(records) == "Last"


def test_missing_name_and_title_returns_none():
    assert session_name([{}, {"type": "agent-name", "agentName": ""}]) is None
