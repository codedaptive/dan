# codechi:test zut
from pathlib import Path
from types import SimpleNamespace

import pytest
from dan.landing.checks.slots import cmd_g7_check
from dan.model.process import Result
from dan.testing.landing_folders import folder_case


@pytest.mark.parametrize(
    "env, ran, code, line",
    [
        (
            {},
            [],
            5,
            "G7 check: team demo has no env.ZONE_CHECK_CMD in its manifest; add it (empty for a make-only team)",
        ),
        ({"ZONE_CHECK_CMD": ""}, [("make", "--no-print-directory", "check")], 0, None),
        ({"ZONE_CHECK_CMD": "lint"}, [("sh", "-c", 'lint "$@"', "zone-check", "app")], 0, None),
    ],
    ids=["absent", "empty", "set"],
)
def test_g7_check_runs_the_team_command_or_refuses_without_one(env, ran, code, line, capsys):
    ports = folder_case()
    ports.env = env
    ports.cwd = lambda: "/"
    calls = []

    def program(invocation):
        calls.append(invocation.argv)
        return 0, Result(0, b"ok\n")

    ports.proc.programs["make"] = program
    ports.proc.programs["sh"] = program
    team = SimpleNamespace(manifest=Path("/teams/demo.toml"))
    with pytest.raises(BaseException) as stop:
        cmd_g7_check(ports, team, SimpleNamespace(folders=["app=app"]))
    err = capsys.readouterr().err
    assert issubclass(stop.type, SystemExit)
    assert stop.value.code == code
    assert calls == ran
    if line is None:
        assert err == ""
    else:
        assert err.splitlines() == [line]
