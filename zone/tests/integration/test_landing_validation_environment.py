#!/opt/homebrew/bin/python3 -u
# codechi:test zit
"""Remote validation passes the landing environment to land-check over ssh."""
import shlex
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from dan.landing.validation import check
from dan.paths.env_name import env_name
from dan.testing.validation import validation_inputs


class RemoteLandingEnvironmentTests(unittest.TestCase):
    def remote_command(self, value):
        team = SimpleNamespace(zones={}, cfg={}, m={"env": {env_name("CODETEAM_KINDS_BY_NAME"): value}}, root=Path("/checkout"))
        tier = {"host": "test-host", "path": "~/validation", "suite": "test-suite"}
        response = SimpleNamespace(stdout='{"hash":"abc123","result":"pass"}', stderr="", returncode=0)
        with patch.object(check, "toolchain_fp", return_value="fingerprint"), \
                patch.object(check, "toolchain_cmd", return_value=""), \
                patch.object(check, "ssh", return_value=response) as ssh:
            ports = validation_inputs(hang_settings=lambda _: {
                env_name("CODETEAM_HANG_WINDOW"): "600", env_name("CODETEAM_HANG_CPU_PCT"): "1"})
            check.run_land_check(ports, team, tier, "abc123", "validation")
        return ssh.call_args.args[2]

    def test_remote_kinds(self):
        for value in ("1", "0"):
            with self.subTest(value=value):
                command = self.remote_command(value)
                if value == "1":
                    words = shlex.split(command)
                    self.assertIn(f'{env_name("CODETEAM_KINDS_BY_NAME")}=1',
                                  words[words.index("&&") + 1:words.index("~/bin/land-check")])
                else:
                    self.assertEqual(command,
                        'cd "$HOME"/validation && LAND_KEEP=\'\' GROUP=validation '
                        f'{env_name("CODETEAM_TEST_GROUP")}=validation '
                        "CARGO_INCREMENTAL=0 LAND_LOGS='/checkout/creator/land-check-logs' "
                        f'{env_name("CODETEAM_HANG_WINDOW")}=600 {env_name("CODETEAM_HANG_CPU_PCT")}=1 '
                        "~/bin/land-check abc123 test-suite '' fingerprint")


def test_local_validation_runs_with_machine_lock_held(monkeypatch):
    from dan.model.process import Result

    ports = validation_inputs()
    team = SimpleNamespace(zones={}, cfg={}, m={}, root=Path("/checkout"))
    lock = ports.root / "run/validation-local.lock"
    ports.files.ensure_folder(lock.parent)
    token = ports.files.lock(lock, timeout=0)
    assert token is not None
    monkeypatch.setattr(check, "team_env", lambda ports, team, group: {})
    monkeypatch.setattr(check, "toolchain_fp", lambda ports, tier: "fingerprint")

    def run(invocation):
        assert "sh .git/land-check abc test" in invocation.argv[-1]
        assert "GROUP=validation" in invocation.argv[-1]
        return 0, Result(0, b'suite output\n{"hash":"abc","result":"pass"}\n')

    ports.proc.programs["/bin/sh"] = run
    tier = {"local": True, "path": str(ports.root), "suite": "test"}
    try:
        assert check.run_land_check(ports, team, tier, "abc", "validation") == {"hash": "abc", "result": "pass"}
        assert len(ports.proc.processes) == 1
        assert not ports.files.exists(lock.with_suffix(".lock.tickets"))
    finally:
        ports.files.unlock(token)
