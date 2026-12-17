# codechi:test zit
"""Only test-one should replace the caller's temporary directory."""
import json

from dan.model.process import Result
from dan.zone.cmd_test_run import cmd_test
from dan.zone.record_path import record_path


def test_test_command_keeps_callers_tmpdir_and_records_key_salt_and_command(checkout, tmp_path):
    p = checkout.ports
    caller_tmp = tmp_path / "caller-tmp"
    p.files.ensure_folder(caller_tmp)
    p.env.update(TEST_OUT=str(tmp_path / "command-output"), TMPDIR=str(caller_tmp))
    command = 'printf %s "$TMPDIR" > "$TEST_OUT"'

    def shell(call):
        assert call.argv == ("sh", "-c", command)
        p.files.write_atomic(call.env["TEST_OUT"], call.env["TMPDIR"])
        return 0, Result(0)

    p.proc.programs["sh"] = shell
    result = checkout.run(cmd_test, "--key", "fixed-key", "--salt", "fixed-salt", "--", "sh", "-c", command)
    assert result.returncode == 0, result.stdout + result.stderr
    assert p.files.read_text(p.env["TEST_OUT"]).rstrip("/") == str(caller_tmp)
    record = json.loads(checkout.read(record_path(checkout.root, "fixed-key")))
    assert (record["key"], record["salt"]) == ("fixed-key", "fixed-salt")
    assert record["command"] == 'sh -c printf %s "$TMPDIR" > "$TEST_OUT"'
    assert str(caller_tmp) not in json.dumps(record)
