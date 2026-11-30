#!/opt/homebrew/bin/python3 -u
"""Remote validation passes the landing environment to land-check over ssh."""
import importlib
import shlex
import unittest
from types import SimpleNamespace
from unittest.mock import patch

setup = importlib.import_module("land-v55-setup")

module = setup.load_entry("cl_remote_env", run={"stdout": "", "stderr": "", "returncode": 0})


class RemoteLandingEnvironmentTests(unittest.TestCase):
    def remote_command(self, value):
        team = SimpleNamespace(zones={}, cfg={}, m={"env": {"CODETEAM_KINDS_BY_NAME": value}})
        tier = {"host": "test-host", "path": "~/validation", "suite": "test-suite"}
        response = SimpleNamespace(stdout='{"hash":"abc123","result":"pass"}', stderr="", returncode=0)
        with patch.object(module, "toolchain_fp", return_value="fingerprint"), \
                patch.object(module, "toolchain_cmd", return_value=""), \
                patch.object(module, "ssh", return_value=response) as ssh:
            module.run_land_check(team, tier, "abc123", "validation")
        return ssh.call_args.args[1]

    def test_remote_kinds(self):
        for value in ("1", "0"):
            with self.subTest(value=value):
                command = self.remote_command(value)
                if value == "1":
                    words = shlex.split(command)
                    self.assertIn("CODETEAM_KINDS_BY_NAME=1", words[words.index("&&") + 1:words.index("~/bin/land-check")])
                else:
                    self.assertEqual(command,
                        'cd "$HOME"/validation && LAND_KEEP=\'\' GROUP=validation CODETEAM_TEST_GROUP=validation '
                        'CARGO_INCREMENTAL=0 CODETEAM_HANG_WINDOW=600 CODETEAM_HANG_CPU_PCT=1 '
                        "~/bin/land-check abc123 test-suite '' fingerprint")


if __name__ == "__main__":
    unittest.main()
