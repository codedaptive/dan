"""Tests for collect/team_flags.py: a team's state and heartbeat age from its folder."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from deck_support import NOW, CollectReaderCase, assert_same, put_file  # noqa: E402
from codeteam2.deck.collect.team_flags import team_flags  # noqa: E402


class CollectTests(CollectReaderCase):
    """The collect package: each reader on fixture files. A failing source gives None or "?", never an exception."""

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
                assert_same(self, team_flags(home, NOW)[key], want)


if __name__ == "__main__":
    unittest.main()
