# codechi:test zut
"""Restart marks respect the one-hour turn-end deadline."""
import pytest

from dan.scheduler.restart_marked import restart_marked


@pytest.mark.parametrize("status, pending, rec, turn_ends, acts, expected, stamp", [
    pytest.param("idle", {"alpha": [(1, 9000, "REQUEST", False)]},
                 {"restart_marked_at": 6401}, {"alpha"}, [("deliver", "alpha", 1)],
                 [("deliver", "alpha", 1)], 6401, id="mail-before-hour"),
    pytest.param("idle", {}, {"restart_marked_at": 6401, "bg_until": 11000}, {"alpha"}, [],
                 [], 6401, id="background-before-hour"),
    pytest.param("working", {"alpha": [(1, 9000, "REQUEST", False), (2, 9000, "REQUEST", False)]},
                 {"restart_marked_at": 6400}, {"alpha"},
                 [("deliver", "alpha", 1), ("deliver", "alpha", (2,)), ("deliver", "other", 3)],
                 [("deliver", "other", 3), ("restart", "alpha", "asked", (1, 2))], 6400, id="mail-at-hour"),
    pytest.param("working", {}, {"restart_marked_at": 6400, "bg_until": 11000}, {"alpha"}, [],
                 [("restart", "alpha", "asked", ())], 6400, id="background-at-hour"),
    pytest.param("working", {"alpha": [(1, 9000, "REQUEST", False)]},
                 {"restart_marked_at": 6400}, set(), [], [], 6400, id="no-turn-end"),
    pytest.param("idle", {}, {"restart_marked_at": 6401}, set(), [],
                 [("restart", "alpha", "sleep", ())], 6401, id="idle-before-hour"),
    pytest.param("idle", {"alpha": [(1, 9000, "REQUEST", False)]}, {}, {"alpha"}, [],
                 [], 10000, id="unstamped-busy"),
])
def test_restart_marked(status, pending, rec, turn_ends, acts, expected, stamp):
    st = {"alpha": {"restart_pending": True, **rec}}
    assert restart_marked(["alpha"], {"alpha": status}, pending, st, 10000, turn_ends,
                          held=frozenset(), acts=acts) == expected
    assert st["alpha"]["restart_marked_at"] == stamp
