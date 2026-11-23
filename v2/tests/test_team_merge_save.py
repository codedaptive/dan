"""Tests for saving a newer start's fields together."""
import tempfile
import unittest
from pathlib import Path

from conftest import integration_only
from codeteam2.team import Team


# integration: saves and loads real state in a temporary folder
@integration_only
class TeamMergeSaveTests(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.team = object.__new__(Team)
        self.team.dir = Path(self.d.name)

    def test_save_moves_newer_start_whole(self):
        team = self.team
        team.save_state({"a": {"sid": "old", "starting_at": 100, "first_turn_seen": False,
                               "startup_mids": [3], "awaiting_turn": False, "last_mids": [],
                               "wake_requested": None, "status": "idle"}})
        base = team.load_state()
        st = {"a": {**base["a"], "first_turn_seen": True, "startup_mids": [], "status": "working"}}
        team.save_state({"a": {"sid": "new", "starting_at": 200, "first_turn_seen": False,
                               "startup_mids": [7], "awaiting_turn": False, "last_mids": [],
                               "wake_requested": None, "status": "starting"}})
        team.save_state(st, base)
        rec = team.load_state()["a"]
        self.assertEqual((rec["sid"], rec["starting_at"], rec["first_turn_seen"], rec["startup_mids"],
                          rec["awaiting_turn"], rec["last_mids"], rec["wake_requested"]),
                         ("new", 200, False, [7], False, [], None))
