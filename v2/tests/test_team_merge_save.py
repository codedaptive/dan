# codechi:test rit
"""Tests for saving a newer start's fields together."""
from dan.team.team import Team


def test_save_moves_newer_start_whole(tmp_path, team_inputs):
    team = Team(*team_inputs(tmp_path, env={"HOME": str(tmp_path)}))
    team.save_state({"a": {"sid": "old", "starting_at": 100, "first_turn_seen": False,
                           "startup_mids": [3], "awaiting_turn": False, "last_mids": [],
                           "deliveries": [{"mid": 3, "address": "t1", "attempt": 1}],
                           "wake_requested": None, "status": "idle"}})
    base = team.load_state()
    st = {"a": {**base["a"], "first_turn_seen": True, "startup_mids": [], "status": "working",
                "deliveries": [{"mid": 3, "address": "t1", "attempt": 2}]}}
    team.save_state({"a": {"sid": "new", "starting_at": 200, "first_turn_seen": False,
                           "startup_mids": [7], "awaiting_turn": True, "last_mids": [9],
                           "deliveries": [{"mid": 7, "address": "t2", "attempt": 1}],
                           "wake_requested": 150, "status": "starting"}})
    team.save_state(st, base)
    rec = team.load_state()["a"]
    assert (rec["sid"], rec["starting_at"], rec["first_turn_seen"], rec["startup_mids"],
                      rec["awaiting_turn"], rec["last_mids"], rec["wake_requested"], rec["deliveries"]) == (
                     "new", 200, False, [7], True, [9], 150, [{"mid": 7, "address": "t2", "attempt": 1}])
