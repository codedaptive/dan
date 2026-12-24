# codechi:test zut
"""Swift suite selection is read-only. Only the runner starts a child."""
import re
from pathlib import Path

import pytest

from dan.model.errors import GitError, ProcessError
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.testing.zone import fake_tree
from dan.zone.cmd_test_one import cmd_test_one
from dan.zone.swift_suites import SwiftRun, run_swift, swift_plan


@pytest.mark.parametrize("suite,expected", [
    ("UnitOnly", [("unit", "KitTests")]),
    ("IntegrationOnly", [("integration", "FlowTests")]),
    ("Shared", [("unit", "KitTests"), ("integration", "FlowTests")]),
    ("Missing", []),
], ids=["unit", "integration", "both", "neither"])
def test_swift_plan(zone_ports, tmp_path, suite, expected):
    fake_tree(zone_ports.files, tmp_path / "Kit", {
        "Package.swift": '''
            .testTarget(name: "KitTests", dependencies: ["Kit"]),
            .testTarget(name: "FlowTests", dependencies: [.product(name: "Kit", package: "kit")],
                        path: "./Tests/Integration/Flows"),
            .testTarget(name: "Benchmarks", path: "Tests/Validation")
        ''',
        "Tests/KitTests/A.swift": "final class UnitOnly: XCTestCase {}\n@Suite struct Shared {}",
        "Tests/Integration/Flows/Nested/B.swift": '@Suite("Read") struct IntegrationOnly {}\nstruct Shared {}',
        "Tests/Integration/Flows/Missing.swift": "// struct Missing {}\nclass MissingMore: XCTestCase {}",
        "Tests/Validation/Load.swift": "@Suite struct Missing {}",
        "tests/test_other.py": "def test_other(): pass",
    })
    zone_ports.env["SWIFT_TEST_ARGS"] = f"--filter {suite}"
    runs = swift_plan(tmp_path, "Kit", ports=zone_ports)
    assert [run.group for run in runs] == [group for group, _ in expected]
    for run, (_, module) in zip(runs, expected, strict=True):
        assert run.argv[:-1] == (str(tmp_path / "bin/swift"), "test", "--package-path", "Kit", "--filter")
        pattern = re.compile(run.argv[-1])
        assert pattern.search(f"{module}.{suite}/testRead")
        assert pattern.search(f"{module}/{suite}/testWrite()")
        assert not pattern.search(f"{module}.{suite}More/testRead")
        assert not pattern.search(f"Other.{suite}/testRead")
    assert not zone_ports.proc.processes


@pytest.mark.parametrize("suite,code", [
    ("Shared", 0), ("CompiledOut", 6), ("Broken", 1),
])
def test_run_swift(zone_ports, tmp_path, capsys, suite, code):
    swift = str(tmp_path / "bin/swift")
    zone_ports.env.update({
        "SWIFT_TEST_ARGS": f"--filter {suite}",
        "GROUP": "unit",
        env_name("CODETEAM_BUILDQ_TICKET"): "ticket",
    })
    plan = [SwiftRun("integration", (swift, "test", "--package-path", "Kit", "--filter", f"^Flow[./]{suite}[./]"))]

    def run(call):
        assert call.cwd == tmp_path
        assert call.env["GROUP"] == call.env[env_name("CODETEAM_TEST_GROUP")] == "integration"
        assert call.env[env_name("CODETEAM_BUILDQ_TICKET")] == "ticket"
        candidates = ["KitTests.Shared/test", "Flow.SharedMore/test", "Flow.Shared/test", "Flow.Broken/test"]
        chosen = [name for name in candidates if re.search(call.argv[-1], name)]
        return 0, Result(int("Flow.Broken/test" in chosen), f"Test run with {len(chosen)} tests\n".encode())

    zone_ports.proc.programs[swift] = run
    assert run_swift(plan, tmp_path, "Kit", ports=zone_ports) == code
    assert zone_ports.env["GROUP"] == "unit"
    out = capsys.readouterr().out
    assert f"Test run with {int(code != 6)} tests\n" in out
    assert out.endswith("test-one: Kit: the filter selected no test\n") == (code == 6)


def test_swift_empty_plan(zone_ports, tmp_path, capsys):
    fake_tree(zone_ports.files, tmp_path, {
        "team.toml": '[land]\nroot_files = []',
        "Kit/Package.swift": '.testTarget(name: "KitTests")',
        "Kit/tests/test_unrelated.py": "def test_other(): pass",
        "Kit/tests/check.sh": "exit 0",
    })
    zone_ports.env.update({
        "SWIFT_TEST_ARGS": "--filter Missing",
        env_name("CODETEAM_MANIFEST"): str(tmp_path / "team.toml"),
    })
    assert cmd_test_one(["Kit"], ports=zone_ports) == 6
    assert capsys.readouterr().out == "test-one: Kit: the filter selected no test\n"
    assert not zone_ports.proc.processes


@pytest.mark.parametrize(
    "run,target,change,ran,expected,module,group,context,raises",
    [
        ("integration", "Kit/Tests/Integration/Flows", "committed", 3, 0, "FlowTests", "integration", "wo", None),
        ("integration", "Kit/Tests/Integration/Flows", "untracked", 3, 0, "FlowTests", "integration", "wo", None),
        ("integration", "Kit/Tests/Integration/Flows", "committed", 0, 6, "FlowTests", "integration", "wo", None),
        ("integration", "Kit/Tests/Integration/Other", "committed", 3, 5, None, None, "wo", None),
        ("integration", "Kit/Tests/Integration", "committed", 3, 5, None, None, "wo", None),
        ("integration", "Kit/Tests/Integration/Loose", "loose", 3, 5, None, None, "wo", None),
        ("integration", "Kit/Tests/Validation/Bench", "bench", 3, 0, "Bench", "validation", "wo", None),
        ("unit", "Kit/Tests/Integration/Flows", "committed", 3, 0, "FlowTests", "integration", "wo", None),
        ("integration", ".", "committed", 3, 5, None, None, "wo", None),
        ("integration", "Kit/Tests/Integration/Flows", "committed", 3, 0, "FlowTests", "integration", "landing", None),
        ("integration", "Kit/Tests/Integration/Flows", "committed", 3, 0, None, None, "zwt", None),
        pytest.param("integration", "Kit/Tests/Integration/Flows", "committed", 3, 5, None, None, "wo",
                     GitError("request changes failed"), id="request-changes-git-error"),
        pytest.param("integration", "Kit/Tests/Integration/Flows", "committed", 3, 5, None, None, "wo",
                     OSError("request changes failed"), id="request-changes-os-error"),
        pytest.param("integration", "Kit/Tests/Integration/Flows", "committed", 3, 5, None, None, "wo",
                     ValueError("request changes failed"), id="request-changes-value-error"),
        pytest.param("integration", "Kit/Tests/Integration/Flows", "committed", 3, 5, None, None, "wo",
                     ProcessError("request changes failed"), id="request-changes-process-error"),
        pytest.param("integration", "Kit/Tests/Integration/Flows", "committed", 3, None, None, None, "wo",
                     RuntimeError("request changes failed"), id="request-changes-runtime-error"),
    ],
    ids=["committed", "untracked", "zero-tests", "unchanged", "parent", "undeclared", "validation-run", "unit-run",
         "root", "landing", "not-request-folder", "request-changes-git-error", "request-changes-os-error",
         "request-changes-value-error", "request-changes-process-error", "request-changes-runtime-error"],
)
def test_swift_request_target(zone_ports, tmp_path, capsys, run, target, change, ran, expected, module, group, context,
                              raises):
    ports = zone_ports
    main = str(tmp_path)
    request = Path("/work/team-x/zwt/zonetool" if context == "zwt" else "/work/team-x/wo/zonetool/req")
    repo = str(request)
    sources = {
        "team.toml": "[land]\nroot_files = []",
        "Kit/Package.swift": '''
            .testTarget(name: "FlowTests", path: "Tests/Integration/Flows"),
            .testTarget(name: "OtherFlows", path: "Tests/Integration/Other"),
            .testTarget(name: "Bench", path: "Tests/Validation/Bench")
        ''',
        "Kit/Tests/Integration/Flows/Read.swift": "struct Read {}",
        "Kit/Tests/Integration/Other/Other.swift": "struct Other {}",
        "Kit/Tests/Validation/Bench/Bench.swift": "struct Bench {}",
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
    ports.env.update({"GROUP": run, env_name("CODETEAM_MANIFEST"): str(request / "team.toml")})
    if context == "landing":
        ports.env[env_name("CODETEAM_LANDING")] = "1"
    changed = ("Kit/Tests/Validation/Bench/Bench.swift" if change == "bench" else
               "Kit/Tests/Integration/Loose/Loose.swift" if change == "loose" else
               "Kit/Tests/Integration/Flows/New.swift" if change == "untracked" else
               "Kit/Tests/Integration/Flows/Read.swift")
    fake_tree(ports.files, request, {changed: "struct Changed {}"})
    ports.git.working(repo).files[changed] = b"struct Changed {}"
    if change != "untracked":
        ports.git.stage(repo)
        ports.git.commit(repo, "change")
    if raises is not None:
        def request_changes(_root):
            raise raises

        ports.request_changes = request_changes
    swift = str(ports.root / "bin/swift")
    ports.proc.programs[swift] = lambda call: (0, Result(0, f"Test run with {ran} tests\n".encode()))

    if isinstance(raises, RuntimeError):
        with pytest.raises(RuntimeError):
            cmd_test_one([target], ports=ports)
        return
    result = cmd_test_one([target], ports=ports)
    calls = [process.invocation for process in ports.proc.processes.values()]
    captured = capsys.readouterr()
    assert result == expected
    if expected == 5:
        assert captured.err.startswith("REFUSED")
    if module is None:
        assert calls == []
    else:
        assert len(calls) == 1
        assert calls[0].argv[:-1] == (swift, "test", "--package-path", "Kit", "--filter")
        pattern = re.compile(calls[0].argv[-1])
        assert pattern.search(f"{module}.Read/testA")
        assert pattern.search(f"{module}/Read/testA()")
        assert not pattern.search(f"{module}More.Read/testA")
        assert not pattern.search("OtherFlows.Read/testA")
        assert calls[0].env["GROUP"] == calls[0].env[env_name("CODETEAM_TEST_GROUP")] == group
