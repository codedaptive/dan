"""Tests for codeteam2.deck.collect's team_manifests over a fixture home and devlop folder."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.deck.collect.team_manifests import team_manifests  # noqa: E402


class TeamManifestsTest(unittest.TestCase):
    """The deck shows a team whose manifest lives in its own repo (codeteam-jj, D380), beside production's teams/."""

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
            ("a team keeping its own manifest is shown and production wins a name", None,
             ["codeteam/teams/codeteam.toml", "devlop/team-codeteam-jj/design/codeteam-jj/teams/codeteam-jj.toml",
              "codeteam/teams/moot.toml"]),
            ("a fixture folder is all a test sees", self.home / "teams",
             ["codeteam/teams/codeteam.toml", "codeteam/teams/moot.toml"]),
        ]
        for name, teams_dir, want in rows:
            with self.subTest(name):
                got = team_manifests(teams_dir, home=self.home, devlop=self.devlop)
                self.assertEqual([str(p.relative_to(self.root)) for p in got], want)



if __name__ == "__main__":
    unittest.main()
