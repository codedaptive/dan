# codechi:test zit
from pathlib import Path

import pytest
from dan.zone.grant_key import grant_key
from dan.zone.key_short import key_short


@pytest.mark.parametrize("key, expected", [
    pytest.param(
        "one . owns=a:b test-group=integration env:X=1",
        ". test-group=integration env:X=1",
        id="remove-owns",
    ),
    pytest.param("one pk/A", "pk/A", id="without-owns"),
])
def test_key_short(key, expected):
    assert key_short(key) == expected


@pytest.mark.parametrize("counted, words, expected", [
    pytest.param(
        ["one . owns=a:b", "one . owns=a:b test-group=integration env:X=1"],
        [".", "test-group=integration", "env:X=1"],
        ("one . owns=a:b test-group=integration env:X=1", ["one . owns=a:b test-group=integration env:X=1"]),
        id="integration",
    ),
    pytest.param(
        ["one . owns=a:b", "one . owns=a:b test-group=integration env:X=1"],
        ["env:X=1", ".", "test-group=integration"],
        ("one . owns=a:b test-group=integration env:X=1", ["one . owns=a:b test-group=integration env:X=1"]),
        id="reordered",
    ),
    pytest.param(
        ["one . owns=a:b", "one . owns=a:b test-group=integration env:X=1"],
        ["."], ("one . owns=a:b", ["one . owns=a:b"]), id="unit-alone",
    ),
    pytest.param(
        ["one pk/A owns=a"], ["./pk/A"],
        ("one pk/A owns=a", ["one pk/A owns=a"]), id="dot-spelling",
    ),
    pytest.param(["one pk/A owns=a"], ["pk/B"], (None, []), id="no-match"),
    pytest.param(
        ["one . owns=a", "one . owns=b"], ["."],
        (None, ["one . owns=a", "one . owns=b"]), id="several-matches",
    ),
    pytest.param([], ["one", "pk/A"], ("one pk/A", []), id="full-key"),
    pytest.param([], ["review", "u1"], ("review u1", []), id="review-key"),
])
def test_grant_key(zone_ports, counted, words, expected):
    assert grant_key(counted, words, Path("/tmp/r"), ports=zone_ports) == expected
