import json
from pathlib import Path

import pytest

from dan.fakes.proc import FakeProc
from dan.model.process import Result
from dan.runtime.codex_mcp_add import codex_mcp_add
from dan.runtime.codex_mcp_remove import codex_mcp_remove
from dan.testing.scheduler_codex import install_record_stand_in


@pytest.mark.parametrize(
    "steps, changes, remaining",
    [
        pytest.param(
            [("add", "ccdan", ("--", "ccdan-mcp"), True)],
            [("/opt/codex/bin/codex", "mcp", "add", "ccdan", "--", "ccdan-mcp")],
            {"ccting", "mootx01", "ccdan"}, id="add-missing",
        ),
        pytest.param(
            [("add", "ccting", ("--url", "http://x"), False),
             ("remove", "ccting", (), False)], [],
            {"ccting", "mootx01"}, id="add-already-installed",
        ),
        pytest.param(
            [("add", "ccdan", ("--url", "http://x"), True),
             ("remove", "ccdan", (), True), ("remove", "ccdan", (), False)],
            [("/opt/codex/bin/codex", "mcp", "add", "ccdan", "--url", "http://x"),
             ("/opt/codex/bin/codex", "mcp", "remove", "ccdan")],
            {"ccting", "mootx01"}, id="remove-dan-added",
        ),
        pytest.param(
            [("remove", "mootx01", (), False)], [],
            {"ccting", "mootx01"}, id="remove-preexisting",
        ),
    ],
)
def test_codex_mcp(steps, changes, remaining, shared_files):
    shared_files.home = Path("/home/user")
    shared_files.ensure_folder("/home/user/codex-home")
    proc = FakeProc(shared_files.clock, files=shared_files)
    record = install_record_stand_in("/opt/codex/bin/codex")
    environ = {"CODEX_HOME": "/home/user/codex-home"}
    servers = {"ccting", "mootx01"}
    calls = []

    def codex(invocation):
        argv = invocation.argv
        calls.append((argv, invocation.env.get("CODEX_HOME")))
        if argv[1:] == ("mcp", "list", "--json"):
            return 0, Result(0, json.dumps([{"name": n} for n in sorted(servers)]).encode())
        if argv[1:3] == ("mcp", "add"):
            servers.add(argv[3])
        elif argv[1:3] == ("mcp", "remove"):
            servers.remove(argv[3])
        else:
            pytest.fail(f"unexpected codex call: {argv}")
        return 0, Result(0)

    proc.programs["/opt/codex/bin/codex"] = codex
    for operation, name, server, expected in steps:
        if operation == "add":
            result = codex_mcp_add(proc, shared_files, record, environ, name, server)
        else:
            result = codex_mcp_remove(proc, shared_files, record, environ, name)
        assert result is expected

    assert [argv for argv, _ in calls if argv[1:3] in (("mcp", "add"), ("mcp", "remove"))] == changes
    if any(operation == "add" for operation, _, _, _ in steps):
        assert ("/opt/codex/bin/codex", "mcp", "list", "--json") in [argv for argv, _ in calls]
    assert servers == remaining
    assert all(home == "/home/user/codex-home" for _, home in calls)
