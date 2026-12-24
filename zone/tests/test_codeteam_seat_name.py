# codechi:test zut
import pytest

from dan.manifest.seats import loop_seat_name, seat_name
from dan.model.errors import ManifestError


@pytest.mark.parametrize("manifest,seat,zone,expected", [
    pytest.param({"seats": {"orchestrator": "Orc"}}, "orchestrator", None, "Orc", id="set-orchestrator"),
    pytest.param({"seats": {"designer": "Design"}}, "designer", None, "Design", id="set-designer"),
    pytest.param({"seats": {"reviewer": "Review"}}, "reviewer", None, "Review", id="set-reviewer"),
    pytest.param({"seats": {"lander": "Land"}}, "lander", None, "Land", id="set-lander"),
    pytest.param({"seats": {"publisher": "Publish"}}, "publisher", None, "Publish", id="set-publisher"),
    pytest.param({"seats": {"security_reviewer": "Security"}}, "security_reviewer", None, "Security", id="set-security-reviewer"),
    pytest.param({"seats": {"coordinator": "Coord"}}, "coordinator", None, "Coord", id="set-coordinator-bare"),
    pytest.param({}, "orchestrator", None, "Orchestrator", id="default-orchestrator"),
    pytest.param({}, "designer", None, "Designer", id="default-designer"),
    pytest.param({}, "reviewer", None, "Reviewer", id="default-reviewer"),
    pytest.param({}, "lander", None, "Lander", id="default-lander"),
    pytest.param({}, "publisher", None, "Publisher", id="default-publisher"),
    pytest.param({}, "security_reviewer", None, "Security reviewer", id="default-security-reviewer"),
    pytest.param({}, "coordinator", None, "Coordinator", id="default-coordinator-bare"),
    pytest.param({"seats": {"coordinator": "Coord"}}, "coordinator", "shared", "Coord-shared", id="set-coordinator-zone"),
    pytest.param({}, "coordinator", "shared", "Coordinator-shared", id="default-coordinator-zone"),
    pytest.param({}, "docs", None, "Docs", id="default-docs"),
    pytest.param({"seats": {"docs": "Scribe"}}, "docs", None, "Scribe", id="set-docs"),
    pytest.param({}, "docs", "shared", "Docs", id="docs-zone-ignored"),
    pytest.param({"orc_name": "Orc-X", "guard": "Kong"}, "orchestrator", None, "Orchestrator", id="ignore-orc-name"),
    pytest.param({"orc_name": "Orc-X", "guard": "Kong"}, "reviewer", None, "Reviewer", id="ignore-guard"),
    pytest.param({"seats": {"designer": "Design"}}, "reviewer", None, "Reviewer", id="missing-seat-key"),
])
def test_seat_name(manifest, seat, zone, expected):
    assert (seat_name(manifest, seat) if zone is None else seat_name(manifest, seat, zone)) == expected


def test_seat_name_unknown():
    with pytest.raises(ValueError):
        seat_name({}, "unknown")


@pytest.mark.parametrize("lookup", [seat_name, loop_seat_name], ids=["seat_name", "loop_seat_name"])
@pytest.mark.parametrize("seats,type_name", [
    pytest.param("x", "str", id="str"),
    pytest.param([], "list", id="list"),
    pytest.param(3, "int", id="int"),
])
def test_seat_name_non_table(lookup, seats, type_name):
    with pytest.raises(ManifestError) as excinfo:
        lookup({"seats": seats}, "orchestrator")
    assert "seats" in str(excinfo.value)
    assert type_name in str(excinfo.value)
