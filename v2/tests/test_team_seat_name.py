# codechi:test rit
from contextlib import nullcontext

import pytest
from dan.manifest.seats import loop_seat_name as seat_name


@pytest.mark.parametrize(
    "manifest, seat, zone, expected",
    [
        ({"seats": {"orchestrator": "Orc-Dan"}}, "orchestrator", None, "Orc-Dan"),
        ({}, "orchestrator", None, "Orchestrator"),
        ({}, "docs", None, "Docs"),
        ({"seats": {"docs": ""}}, "docs", None, "Docs"),
        ({"seats": {"coordinator": "Coord"}}, "coordinator", "loop", "Coord-loop"),
        ({}, "coordinator", "loop", "Coordinator-loop"),
        ({"seats": {"orchestrator": ""}}, "orchestrator", None, "Orchestrator"),
        ({}, "nope", None, None),
    ],
)
def test_seat_name(manifest, seat, zone, expected):
    with pytest.raises(ValueError) if expected is None else nullcontext():
        assert seat_name(manifest, seat, zone) == expected


@pytest.mark.parametrize("manifest,expected", [
    (None, "docs-review"), ({}, "docs-review"), ({"seats": {"docs_review": ""}}, "docs-review"),
    ({"seats": {"docs_review": "Reader"}}, "Reader")])
def test_docs_review_seat_name(manifest, expected):
    from dan.scheduler.runtime_docs_review import docs_review_seat_name
    assert docs_review_seat_name(manifest) == expected
