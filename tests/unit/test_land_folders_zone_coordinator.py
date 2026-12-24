from types import SimpleNamespace

from dan.landing.folders.coordinators import zone_coordinator


def test_zone_coordinator():
    team = SimpleNamespace(m={"seats": {"orchestrator": "Orc-Land"}})
    assert zone_coordinator(team, "orc") == "Orc-Land"
