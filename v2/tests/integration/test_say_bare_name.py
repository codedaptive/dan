"""`say` with a bare team name hands route_away teams/<name>.toml when that file exists, else the bare name.

The argv handed to route_away is unchanged.
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from codeteam2.cli import main
from conftest import integration_module

pytestmark = integration_module


class SayBareNameTests(unittest.TestCase):
    def test_say_routes_bare_team_names(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            cli = root / "v2" / "codeteam2" / "cli.py"
            cli.parent.mkdir(parents=True)
            cli.touch()
            teams = root / "teams"
            teams.mkdir()
            manifest = root / "devlop" / "team-moot" / "team" / "manifest" / "moot.toml"
            manifest.parent.mkdir(parents=True)
            manifest.touch()
            (teams / "moot.toml").symlink_to(manifest)
            for name, expected in (("moot", str(teams / "moot.toml")), ("ghost", "ghost")):
                with self.subTest(name=name):
                    argv = ["say", name, "general", "Orc-Codeteam", "NOTE", "Kong", "hello"]
                    with patch("dan.program.mail.mail_route") as bind, \
                            patch.object(sys.modules["codeteam2.cli"], "__file__", str(cli)), \
                            patch("codeteam2.cli.Team", side_effect=AssertionError("Team constructed")), \
                            patch("codeteam2.cli.Runtime", side_effect=AssertionError("Runtime constructed")):
                        main(argv)
                    bind.return_value.route_away.assert_called_once()
                    routed_manifest, program, routed_args = bind.return_value.route_away.call_args.args
                    self.assertEqual(program, str(root / "v2/bin/codeteam2"))
                    self.assertEqual(routed_manifest, expected)
                    self.assertEqual(routed_args, argv)
