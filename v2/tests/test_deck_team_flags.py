# codechi:test rit
"""Tests for collect/team_flags.py: a team's state and heartbeat age from its folder."""

from loop_support import deck_inputs
from dan.testing.deck import NOW
from deck_support import CollectReaderCase, assert_same, put_file
from dan.deck.collect.team_flags import team_flags


class CollectTests(CollectReaderCase):
    """team_flags on a team folder's marker files: its state and its heartbeat's age."""

    def test_team_flags(self):
        heartbeat = str(int(NOW - 10))
        rows = [
            ("up", {"v2/up": ""}, "state", "up"),
            ("down", {"v2/down": ""}, "state", "down"),
            ("halted", {"v2/up": "", "HALTED": ""}, "state", "HALTED"),
            ("unknown", {}, "state", "?"),
            ("the heartbeat's age", {"v2/up": "", "v2/heartbeat": heartbeat}, "heartbeat_age_s", 10),
            ("no heartbeat", {"v2/up": ""}, "heartbeat_age_s", None),
        ]
        for i, (name, files, key, want) in enumerate(rows):
            home = self.root / f"team-{i}" / "team"
            home.mkdir(parents=True)
            for rel, text in files.items():
                put_file(home / rel, text)
            with self.subTest(name):
                assert_same(self, team_flags(deck_inputs(), home, NOW)[key], want)
