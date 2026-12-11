"""`say` with a bare team name hands route_away teams/<name>.toml when that file exists, else the bare name.

The argv handed to route_away is unchanged.
"""
import json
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
            cli = root / "v2" / "codeteam2" / "cli" / "main.py"
            cli.parent.mkdir(parents=True)
            cli.touch()
            teams = root / "teams"
            teams.mkdir()
            manifest = root / "devlop" / "team-moot" / "team" / "manifest" / "moot.toml"
            manifest.parent.mkdir(parents=True)
            manifest.touch()
            (teams / "moot.toml").symlink_to(manifest)
            share = root / "share"
            share.mkdir()
            (share / "codeteam_mail_route.py").write_text(
                "import json\n"
                "from pathlib import Path\n"
                "def route_away(manifest, codeteam2_path, args):\n"
                "    Path(__file__).with_suffix('.json').write_text(json.dumps([manifest, args]))\n"
                "    return True\n"
            )
            for name, expected in (("moot", str(teams / "moot.toml")), ("ghost", "ghost")):
                with self.subTest(name=name):
                    argv = ["say", name, "general", "Orc-Codeteam", "NOTE", "Kong", "hello"]
                    with patch.object(sys.modules["codeteam2.cli.main"], "__file__", str(cli)), \
                            patch("codeteam2.cli.Team", side_effect=AssertionError("Team constructed")), \
                            patch("codeteam2.cli.Runtime", side_effect=AssertionError("Runtime constructed")):
                        main(argv)
                    routed_manifest, routed_args = json.loads((share / "codeteam_mail_route.json").read_text())
                    self.assertEqual(routed_manifest, expected)
                    self.assertEqual(routed_args, argv)
