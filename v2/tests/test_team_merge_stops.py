"""Unit tests for saving concurrent stop records."""
import contextlib
import copy
import unittest
from types import SimpleNamespace

from codeteam2.team.team_save_state import save_state


class MergeStopsTests(unittest.TestCase):
    def test_save_state_keeps_stop_records_whole(self):
        cases = [
            ("later disk stop",
             {"stopping_at": 100.0, "exit_confirmed": False, "stop_reason": "asked"},
             {"stopping_at": 100.0, "exit_confirmed": True, "stop_reason": "asked"},
             {"stopping_at": 200.0, "exit_confirmed": False, "stop_reason": "sleep"},
             {"stopping_at": 200.0, "exit_confirmed": False, "stop_reason": "sleep"}),
            ("later saver stop",
             {"stopping_at": 100.0, "exit_confirmed": False, "stop_reason": "asked"},
             {"stopping_at": 200.0, "exit_confirmed": False, "stop_reason": "sleep"},
             {"stopping_at": 100.0, "exit_confirmed": True, "stop_reason": "asked"},
             {"stopping_at": 200.0, "exit_confirmed": False, "stop_reason": "sleep"}),
            ("non-stop disk fields",
             {"awaiting_turn": True, "last_mids": [5], "status": "idle"},
             {"awaiting_turn": True, "last_mids": [5], "status": "working"},
             {"awaiting_turn": False, "last_mids": [], "status": "idle"},
             {"awaiting_turn": False, "last_mids": [], "status": "working"}),
        ]
        for name, base, state, disk, expected in cases:
            with self.subTest(name=name):
                written = []
                team = SimpleNamespace(state_lock=contextlib.nullcontext,
                                       _read_state=lambda: {"a": copy.deepcopy(disk)},
                                       _write_state=written.append)
                save_state(team, {"a": copy.deepcopy(state)}, {"a": copy.deepcopy(base)})
                self.assertEqual(written[0]["a"], expected)
