# codechi:test zut
import pytest

from dan.manifest.seats import seat_is_set, seat_name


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
    pytest.param({}, "docs_review", None, "docs-review", id="default-docs-review"),
    pytest.param({"seats": {"docs_review": "Second look"}}, "docs_review", None, "Second look", id="set-docs-review"),
    pytest.param({}, "docs", "shared", "Docs", id="docs-zone-ignored"),
    pytest.param({"orc_name": "Orc-X", "guard": "Kong"}, "orchestrator", None, "Orchestrator", id="ignore-orc-name"),
    pytest.param({"orc_name": "Orc-X", "guard": "Kong"}, "reviewer", None, "Reviewer", id="ignore-guard"),
    pytest.param({"seats": {"designer": "Design"}}, "reviewer", None, "Reviewer", id="missing-seat-key"),
    pytest.param({"seats": {"orchestrator": ""}}, "orchestrator", None, "Orchestrator", id="empty-orchestrator"),
    pytest.param({"seats": {"coordinator": ""}}, "coordinator", "shared", "Coordinator-shared", id="empty-coordinator-zone"),
])
def test_seat_name(manifest, seat, zone, expected):
    assert (seat_name(manifest, seat) if zone is None else seat_name(manifest, seat, zone)) == expected


def test_seat_name_unknown():
    with pytest.raises(ValueError):
        seat_name({}, "unknown")


@pytest.mark.parametrize("manifest,seat,expected", [
    pytest.param({"seats": {"docs": "Scribe"}}, "docs", True, id="set"),
    pytest.param({"seats": {"docs": ""}}, "docs", False, id="empty-docs"),
    pytest.param({"seats": {"orchestrator": ""}}, "orchestrator", False, id="empty-orchestrator"),
    pytest.param({"seats": {"docs_review": "Second look"}}, "docs_review", True, id="set-docs-review"),
    pytest.param({"seats": {"designer": "Design"}}, "docs", False, id="key-left-out"),
    pytest.param({}, "docs", False, id="no-seats-table"),
])
def test_seat_is_set(manifest, seat, expected):
    assert seat_is_set(manifest, seat) is expected


def test_seat_is_set_unknown():
    with pytest.raises(ValueError):
        seat_is_set({"seats": {"unknown": "X"}}, "unknown")


@pytest.mark.parametrize("lookup,seats", [
    pytest.param(seat_name, "Orc", id="seat-name-string"),
    pytest.param(seat_name, ["Orc"], id="seat-name-list"),
    pytest.param(seat_name, 3, id="seat-name-int"),
    pytest.param(seat_is_set, "Orc", id="seat-is-set-string"),
    pytest.param(seat_is_set, ["Orc"], id="seat-is-set-list"),
    pytest.param(seat_is_set, 3, id="seat-is-set-int"),
])
def test_non_table_seats(lookup, seats):
    with pytest.raises(ValueError) as error:
        lookup({"seats": seats}, "orchestrator")
    assert "[seats]" in str(error.value)
