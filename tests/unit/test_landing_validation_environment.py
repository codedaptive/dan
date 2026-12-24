#!/opt/homebrew/bin/python3 -u
# codechi:test zit
"""Remote validation passes the landing environment to land-check over ssh."""
import shlex
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from dan.landing.validation import check
from dan.testing.validation import validation_inputs


class RemoteLandingEnvironmentTests(unittest.TestCase):
    def remote_command(self, value):
        team = SimpleNamespace(zones={}, cfg={}, m={"env": {"CODETEAM_KINDS_BY_NAME": value,
                                                          "CODETEAM_QUEUE_DIR": "/local-only-queue"}})
        tier = {"host": "test-host", "path": "~/validation", "suite": "test-suite"}
        response = SimpleNamespace(stdout='{"hash":"abc123","result":"pass"}', stderr="", returncode=0)
        with patch.object(check, "toolchain_fp", return_value="fingerprint"), \
                patch.object(check, "toolchain_cmd", return_value=""), \
                patch.object(check, "ssh", return_value=response) as ssh:
            ports = validation_inputs(hang_settings=lambda _: {"CODETEAM_HANG_WINDOW": "600", "CODETEAM_HANG_CPU_PCT": "1"})
            ports.here = Path('/local/bin')
            check.run_land_check(ports, team, tier, "abc123", "validation")
        return ssh.call_args.args[2]

    def test_remote_kinds(self):
        for value in ("1", "0"):
            with self.subTest(value=value):
                command = self.remote_command(value)
                words = shlex.split(command)
                self.assertEqual(words.count("codeteam-slot"), 1)
                slot = words.index("codeteam-slot")
                self.assertEqual(words[slot - 1], "CODETEAM_SLOT_CLASS=full")
                self.assertEqual(words[slot:slot + 5], ["codeteam-slot", "--always", "--", "/bin/sh", "-c"])
                child = shlex.split(words[slot + 5])
                for token in ("GROUP=validation", "CODETEAM_TEST_GROUP=validation", "CARGO_INCREMENTAL=0",
                              "CODETEAM_HANG_WINDOW=600", "CODETEAM_HANG_CPU_PCT=1", "~/bin/land-check",
                              "abc123", "test-suite", "fingerprint"):
                    self.assertIn(token, child)
                self.assertEqual("CODETEAM_KINDS_BY_NAME=1" in child, value == "1")
                self.assertNotIn("CODETEAM_QUEUE_DIR", command)
                self.assertNotIn("/local-only-queue", command)


def test_local_validation_runs_with_machine_lock_held(monkeypatch):
    from dan.model.process import Result

    ports = validation_inputs()
    ports.here = Path('/local/bin')
    team = SimpleNamespace(zones={}, cfg={}, m={})
    lock = ports.root / "run/validation-local.lock"
    ports.files.ensure_folder(lock.parent)
    token = ports.files.lock(lock, timeout=0)
    assert token is not None
    monkeypatch.setattr(check, "team_env", lambda ports, team, group: {})
    monkeypatch.setattr(check, "toolchain_fp", lambda ports, tier: "fingerprint")

    def run(invocation):
        words = shlex.split(invocation.argv[-1])
        assert words.count('/local/bin/codeteam-slot') == 1
        slot = words.index('/local/bin/codeteam-slot')
        assert words[slot - 1] == 'CODETEAM_SLOT_CLASS=full'
        assert words[slot:slot + 5] == ['/local/bin/codeteam-slot', '--always', '--', '/bin/sh', '-c']
        child = shlex.split(words[slot + 5])
        assert ['sh', '.git/land-check', 'abc', 'test'] == child[child.index('sh'):child.index('sh') + 4]
        assert 'GROUP=validation' in child
        return 0, Result(0, b'suite output\n{"hash":"abc","result":"pass"}\n')

    ports.proc.programs["/bin/sh"] = run
    tier = {"local": True, "path": str(ports.root), "suite": "test"}
    try:
        assert check.run_land_check(ports, team, tier, "abc", "validation") == {"hash": "abc", "result": "pass"}
        assert len(ports.proc.processes) == 1
        assert not ports.files.exists(lock.with_suffix(".lock.tickets"))
    finally:
        ports.files.unlock(token)


@pytest.mark.parametrize('rc,stderr,stdout,expected', [
    (7, 'noise\nccdan slot: unavailable\n', '{"result":"pass"}\n', 'queue fault'),
    (2, 'ccdan slot: unavailable\n', '{"result":"pass"}\n', 'queue fault'),
    (4, 'ccdan slot: unavailable\n', '{"result":"pass"}\n', 'queue fault'),
    (7, 'ccdan land slot: started 103\nccdan slot: ARGV started and was stopped by the runner\'s reap\n',
     '{"result":"pass"}\n', 'queue fault'),
    (2, 'ccdan land slot: started 103\nccdan slot: child diagnostic\n', '{"result":"fail"}\n', 'fail'),
    (4, 'ccdan land slot: started 103\nccdan slot: child diagnostic\n', '{"result":"fail"}\n', 'fail'),
    (7, 'child failure\n', '{"result":"fail"}\n', 'fail'),
    (2, 'child failure\n', '{"result":"fail"}\n', 'fail'),
    (4, 'child failure\n', '{"result":"fail"}\n', 'fail'),
    (7, 'child failure\n', 'no json\n', 'error'),
    (2, 'child failure\n', 'no json\n', 'error'),
    (4, 'child failure\n', 'no json\n', 'error'),
], ids=['fault-7', 'fault-2', 'fault-4', 'reap-7', 'child-2-after-start', 'child-4-after-start',
        'child-json-7', 'child-json-2', 'child-json-4',
        'child-error-7', 'child-error-2', 'child-error-4'])
def test_run_land_check_decodes_slot_faults(rc, stderr, stdout, expected):
    from dan.model.process import Result

    ports = validation_inputs()
    ports.env = {}
    ports.here = Path('/local/bin')
    ports.proc.programs['sh'] = lambda invocation: (0, Result(0, b'fingerprint'))
    ports.proc.programs[ports.own] = lambda invocation: (0, Result(rc, stdout.encode(), stderr.encode()))
    team = SimpleNamespace(zones={}, cfg={}, m={})
    tier = {'host': 'test-host', 'path': '/clone', 'suite': 'test'}
    result = check.run_land_check(ports, team, tier, 'abc', 'validation')
    assert result['result'] == expected
    if expected == 'queue fault':
        assert result['detail'] == stderr.strip().splitlines()[-1]
    if rc == 7 and 'ccdan land slot: started ' in stderr:
        assert result['slot_stopped'] is True
    else:
        assert 'slot_stopped' not in result


@pytest.mark.parametrize('script,detail,stopped', [
    ("printf '%s\\n' 'ccdan slot: unavailable' >&2\nexit 7\n", 'ccdan slot: unavailable', False),
    ("printf '%s\\n' 'ccdan slot: deadline' >&2\nexit 4\n", 'ccdan slot: deadline', False),
    ("shift 2\n\"$@\"\nprintf '%s\\n' \"ccdan slot: ARGV started and was stopped by the runner's reap\" >&2\nexit 7\n",
     "ccdan slot: ARGV started and was stopped by the runner's reap", True),
], ids=['pre-start', 'late-grant', 'reap'])
def test_run_land_check_stand_in_queue_fault(tmp_path, script, detail, stopped):
    from dan.adapters.proc import ProcAdapter

    stand_in = tmp_path / 'stand-in'
    stand_in.mkdir()
    slot = stand_in / 'codeteam-slot'
    slot.write_text('#!/bin/sh\n' + script)
    slot.chmod(0o755)
    clone = tmp_path / 'clone'
    (clone / '.git').mkdir(parents=True)
    marker = tmp_path / 'argv-ran'
    (clone / '.git' / 'land-check').write_text(f'touch {shlex.quote(str(marker))}\n')
    ports = validation_inputs()
    ports.here, ports.home, ports.env, ports.proc = stand_in, tmp_path, {}, ProcAdapter()
    team = SimpleNamespace(zones={}, cfg={}, m={'env': {'TMPDIR': str(tmp_path)}}, root=tmp_path,
                           dir=tmp_path, manifest=tmp_path / 'team.toml')
    tier = {'local': True, 'path': str(clone), 'suite': 'test', 'toolchain': ['true']}
    result = check.run_land_check(ports, team, tier, 'abc', 'validation')
    assert result['result'] == 'queue fault'
    assert result['detail'] == detail
    if stopped:
        assert result['slot_stopped'] is True
    else:
        assert 'slot_stopped' not in result
    assert marker.exists() is stopped
