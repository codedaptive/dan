# codechi:test zit
"""A cached command cannot answer a different command on the same tree."""
from dan.model.process import Result
from dan.zone.cmd_test_run import cmd_test


def test_cached_command_identity(checkout):
    calls = []
    def record(call):
        calls.append(call.argv)
        return 0, Result(0)
    checkout.ports.proc.programs["check"] = record
    for arg in ("one", "one", "two", "two"):
        result = checkout.run(cmd_test, "--cached", "--key", "one pkg", "--", "check", arg)
        assert result.returncode == 0
    assert calls == [("check", "one"), ("check", "two")]
