"""Tests for dan.deck.collect's team_manifests over a fixture home and devlop folder."""
from conftest import deck_inputs
import tempfile
import unittest
from pathlib import Path

from dan.deck.collect.team_manifests import team_manifests


class TeamManifestsTest(unittest.TestCase):
    """The deck shows a team whose manifest lives in its own repo (codeteam-jj), beside production's teams/."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.home, self.devlop = self.root / "codeteam", self.root / "devlop"
        for rel in ("codeteam/teams/moot.toml", "codeteam/teams/codeteam.toml",
                    "devlop/team-codeteam-jj/design/codeteam-jj/teams/codeteam-jj.toml",
                    "devlop/team-codeteam-jj/design/codeteam-jj/teams/moot.toml",
                    "devlop/team-codeteam/design/codeteam-maint/teams/codeteam.toml",
                    "devlop/team-moot/design/mootx01/README.md", "devlop/team-bench/team/notes.txt"):
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.root / rel).write_text("")

    def test_team_manifests(self):
        rows = [
            ("a team keeping its own manifest is shown and production wins a name over design", None, [],
             ["codeteam/teams/codeteam.toml", "devlop/team-codeteam-jj/design/codeteam-jj/teams/codeteam-jj.toml",
              "codeteam/teams/moot.toml"]),
            ("a fixture folder is all a test sees", self.home / "teams", [],
             ["codeteam/teams/codeteam.toml", "codeteam/teams/moot.toml"]),
            ("placed manifest only", None, ["devlop/team-x/team/manifest/x.toml"],
             ["devlop/team-x/team/manifest/x.toml"]),
            ("placed wins over design", None,
             ["devlop/team-x/team/manifest/x.toml", "devlop/team-x/design/d/teams/x.toml"],
             ["devlop/team-x/team/manifest/x.toml"]),
            ("placed wins over home", None,
             ["codeteam/teams/x.toml", "devlop/team-x/team/manifest/x.toml"],
             ["devlop/team-x/team/manifest/x.toml"]),
        ]
        for name, teams_dir, files, want in rows:
            with self.subTest(name):
                root = self.root / name if files else self.root
                for rel in files:
                    (root / rel).parent.mkdir(parents=True, exist_ok=True)
                    (root / rel).write_text("")
                got = team_manifests(deck_inputs(), teams_dir, home=root / "codeteam", devlop=root / "devlop")
                self.assertEqual([str(p.relative_to(root)) for p in got], want)
