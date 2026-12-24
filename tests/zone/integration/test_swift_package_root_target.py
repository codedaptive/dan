# codechi:test zit
import re
from pathlib import Path

import pytest

from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.testing.zone import fake_tree
from dan.zone.cmd_test_one import cmd_test_one
from dan.zone.zone_python import zone_python


@pytest.mark.parametrize(
    "target,group,context,expected,matching,excluded,swift_args,pytest_exit",
    [
        pytest.param(".", "integration", "landing", 0,
                     ("FlowTests.Read/testA", "FlowTests/Read/testA()", "OtherFlows.Read/testA"),
                     ("Bench.Read/testA", "KitTests.Read/testA", "FlowTestsMore.Read/testA"), "", 0, id="root-landing"),
        pytest.param(".", "integration", "zwt", 0,
                     ("FlowTests.Read/testA", "FlowTests/Read/testA()", "OtherFlows.Read/testA"),
                     ("Bench.Read/testA", "KitTests.Read/testA", "FlowTestsMore.Read/testA"), "", 0, id="root-zwt"),
        pytest.param(".", "validation", "landing", 0, ("Bench.Read/testA",),
                     ("FlowTests.Read/testA", "OtherFlows.Read/testA", "KitTests.Read/testA"), "", 0,
                     id="root-validation"),
        pytest.param("Kit", "integration", "landing", 0,
                     ("FlowTests.Read/testA", "FlowTests/Read/testA()", "OtherFlows.Read/testA"),
                     ("Bench.Read/testA", "KitTests.Read/testA", "FlowTestsMore.Read/testA"), "", 0,
                     id="nested-landing"),
        pytest.param(".", "integration", "wo", 5, (), (), "", 0, id="root-request-refused"),
        pytest.param("Kit", "integration", "landing", 6, (), (), "--filter Missing", 0, id="nested-missing-filter"),
        pytest.param(".", "integration", "landing", 1,
                     ("FlowTests.Read/testA", "FlowTests/Read/testA()", "OtherFlows.Read/testA"),
                     ("Bench.Read/testA", "KitTests.Read/testA", "FlowTestsMore.Read/testA"), "", 1,
                     id="root-pytest-fails"),
    ],
)
def test_swift_package_root_target(zone_ports, tmp_path, capsys, target, group, context, expected, matching, excluded,
                                   swift_args, pytest_exit):
    ports = zone_ports
    main = str(tmp_path)
    request = Path("/work/team-x/zwt/zonetool" if context == "zwt" else "/work/team-x/wo/zonetool/req")
    repo = str(request)
    owned = f"tests/{group}/test_owned.py"
    sources = {
        "team.toml": "[land]\nroot_files = []",
        owned: "def test_owned(): pass\n",
        str(Path(target) / "Package.swift"): '''
            .testTarget(name: "FlowTests", path: "Tests/Integration/Flows"),
            .testTarget(name: "OtherFlows", path: "./Tests/Integration/Other"),
            .testTarget(name: "Bench", path: "Tests/Validation/Bench"),
            .testTarget(name: "KitTests")
        ''',
        str(Path(target) / "Tests/Integration/Flows/Read.swift"): "struct Read {}",
        str(Path(target) / "Tests/Integration/Other/Other.swift"): "struct Other {}",
        str(Path(target) / "Tests/Validation/Bench/Bench.swift"): "struct Bench {}",
    }
    ports.git.working(main).files.update({name: text.encode() for name, text in sources.items()})
    ports.git.stage(main)
    base = ports.git.commit(main, "base")
    ports.git.create_branch(main, "zone/zonetool", base)
    ports.git.add_worktree(main, repo, base, branch="request")
    fake_tree(ports.files, request, sources)
    if context != "zwt":
        git_dir = Path(ports.git.git_dir(repo))
        fake_tree(ports.files, request, {".git": f"gitdir: {git_dir}\n"})
        fake_tree(ports.files, git_dir, {"wuji-folder.json": '{"kind": "request", "zone": "zonetool"}'})
    ports.cwd = request
    ports.env.update({"GROUP": group, env_name("CODETEAM_MANIFEST"): str(request / "team.toml"), env_name("CODETEAM_OWNS"): owned})
    if context == "landing":
        ports.env[env_name("CODETEAM_LANDING")] = "1"
    if swift_args:
        ports.env["SWIFT_TEST_ARGS"] = swift_args
    swift = str(ports.root / "bin/swift")
    python = zone_python(ports.env)
    ports.proc.programs[swift] = lambda call: (0, Result(0, b"Test run with 3 tests\n"))
    ports.proc.programs[python] = lambda call: (0, Result(pytest_exit, b"1 passed\n" if not pytest_exit else b"1 failed\n"))

    result = cmd_test_one([target], ports=ports)
    calls = [process.invocation for process in ports.proc.processes.values()]
    captured = capsys.readouterr()
    swift_calls = [call for call in calls if call.argv[0] == swift]
    pytest_calls = [call for call in calls if call.argv[0] == python and "pytest" in call.argv]
    if expected == 5:
        assert result == 5
        assert captured.err.startswith("REFUSED")
        assert calls == []
        return
    if swift_args:
        assert result == 6
        assert "test-one: Kit: the filter selected no test" in captured.out
        assert swift_calls == []
        return
    assert len(swift_calls) == 1
    swift_call = swift_calls[0]
    assert swift_call.argv[:-1] == (swift, "test", "--package-path", target, "--filter")
    pattern = re.compile(swift_call.argv[-1])
    for name in matching:
        assert pattern.search(name), name
    for name in excluded:
        assert not pattern.search(name), name
    assert swift_call.env["GROUP"] == swift_call.env[env_name("CODETEAM_TEST_GROUP")] == group
    if target == ".":
        assert len(pytest_calls) == 1
        assert owned in pytest_calls[0].argv
        assert len(calls) == 2
    else:
        assert pytest_calls == []
        assert len(calls) == 1
    assert result == expected
