# codechi:test zit
import json

import pytest

from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.zone.cmd_test_run import cmd_test
from dan.zone.cmd_test_status import cmd_test_status
from dan.zone.record_path import record_path


@pytest.mark.parametrize("landing,changed,initial_exit,answers", [
    pytest.param(True, True, 0, False, id="landing-other-tree-pass"),
    pytest.param(True, False, 0, True, id="landing-same-tree-pass"),
    pytest.param(True, True, 1, False, id="landing-other-tree-fail"),
    pytest.param(False, True, 0, True, id="ordinary-other-tree-pass"),
    pytest.param(True, False, 1, True, id="landing-same-tree-fail"),
    pytest.param(False, False, 1, True, id="ordinary-same-tree-fail"),
])
def test_cmd_test_own_tree(cached_project, zone_ports, capsys, landing, changed, initial_exit, answers):
    edit, _ = cached_project
    p = zone_ports
    if landing:
        p.env[env_name("CODETEAM_LANDING")] = "1"
    edit("pk/A/test_a.py", "def test_name(): pass\n")
    lines = ["FAIL pk/A/test_a.py > suite > test name", "FAILED pk/A/test_a.py::test_name"]
    p.proc.programs["mark"] = lambda call: (0, Result(initial_exit, ("\n".join(lines) + "\n").encode() if initial_exit else b""))
    key = "one pk/A"
    args = ["--cached", "--key", key, "--scope", "pk/A", "--", "mark"]
    assert cmd_test(args, ports=p) == initial_exit
    path = record_path(p.cwd, key)
    first = json.loads(p.files.read_text(path))
    assert first["result"] == ("FAIL" if initial_exit else "PASS")
    if initial_exit:
        assert first["failing_files"] == ["pk/A/test_a.py"]
        assert first["tail"] == lines
    calls = len(p.proc.processes)
    if changed:
        edit("pk/C/c.swift", "changed")
    p.proc.programs["mark"] = lambda call: (0, Result(0, b"fresh run\n"))
    capsys.readouterr()
    exit_code = cmd_test(args, ports=p)
    output = capsys.readouterr().out
    assert len(p.proc.processes) == calls + (0 if answers else 1)
    assert exit_code == (initial_exit if answers else 0)
    record = json.loads(p.files.read_text(path))
    if answers and initial_exit:
        assert record["failing_files"] == first["failing_files"]
        assert record["tail"] == first["tail"]
        for line in lines:
            assert line in output.splitlines() or f"  {line}" in output.splitlines()
    if landing and changed:
        assert record["hash"] != first["hash"]
        assert record["result"] == "PASS"
        assert record["tail"] == ["fresh run"]


def test_cmd_test_status_own_tree(cached_project, zone_ports, capsys):
    edit, run = cached_project
    p = zone_ports
    p.env[env_name("CODETEAM_LANDING")] = "1"
    run("pk/A", True)
    edit("pk/C/c.swift", "changed")
    capsys.readouterr()
    status = cmd_test_status([], ports=p)
    output = capsys.readouterr().out
    assert status == 2
    assert "stale" in output


def test_cmd_test_widening_other_tree(cached_project, zone_ports):
    edit, _ = cached_project
    p = zone_ports
    p.env[env_name("CODETEAM_LANDING")] = "1"
    p.env["ZONE_SCOPE_ALWAYS"] = "scripts:pk/A"
    edit("pk/B/Package.swift", "let p = Package()")
    key = "widening"
    path = record_path(p.cwd, key)
    before_args = ["--cached", "--key", key, "--scope", "pk/B", "--", "mark"]
    after_args = ["--cached", "--key", key, "--scope", "pk/A", "--", "mark"]
    assert cmd_test(before_args, ports=p) == 0
    before = p.files.read_text(path)
    assert json.loads(before)["scope"] == ["pk/A", "pk/B", "scripts"]
    edit("pk/C/c.swift", "changed")
    p.env["ZONE_SCOPE_ALWAYS"] = "scripts"
    seen = []
    p.proc.programs["mark"] = lambda call: (seen.append(p.files.read_text(path)) or 0, Result(0))
    calls = len(p.proc.processes)
    assert cmd_test(after_args, ports=p) == 0
    assert len(p.proc.processes) == calls + 1
    assert seen == [before]
    record = json.loads(p.files.read_text(path))
    assert record["scope"] == ["pk/A!rust", "pk/A/Sources/A", "pk/B", "scripts"]
