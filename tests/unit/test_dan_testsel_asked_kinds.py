# codechi:test zut
import pytest

from dan.testsel.asked_kinds import asked_kinds


@pytest.mark.parametrize(
    "case,zones,changed,selector,expected",
    [
        ("no-selector", ["b", "a", "c"], {"a"}, None,
         [("b", None), ("a", None), ("c", None)]),
        ("selector", ["b", "a", "c"], {"a", "outside"}, "rit_",
         [("b", "rit_"), ("a", None), ("c", "rit_")]),
        ("duplicate-zones", ("a", "b", "a"), set(), "rit_",
         [("a", "rit_"), ("b", "rit_")]),
        ("empty-zones", [], set(), "rit_", []),
    ],
    ids=["no-selector", "selector", "duplicate-zones", "empty-zones"],
)
def test_asked_kinds(case, zones, changed, selector, expected):
    assert list(asked_kinds(zones, changed, selector).items()) == expected, case
