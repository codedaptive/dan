"""Swift suite selection is read-only. Only the runner starts a child."""
import re

import pytest

from dan.model.process import Result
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
    zone_ports.env.update(SWIFT_TEST_ARGS=f"--filter {suite}", GROUP="unit", CODETEAM_BUILDQ_TICKET="ticket")
    plan = [SwiftRun("integration", (swift, "test", "--package-path", "Kit", "--filter", f"^Flow[./]{suite}[./]"))]

    def run(call):
        assert call.cwd == tmp_path
        assert call.env["GROUP"] == call.env["CODETEAM_TEST_GROUP"] == "integration"
        assert call.env["CODETEAM_BUILDQ_TICKET"] == "ticket"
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
        "team.toml": '[land]\nroot_files = ["jin.toml"]',
        "Kit/Package.swift": '.testTarget(name: "KitTests")',
        "Kit/tests/test_unrelated.py": "def test_other(): pass",
        "Kit/tests/check.sh": "exit 0",
    })
    zone_ports.env.update(SWIFT_TEST_ARGS="--filter Missing", CODETEAM_CCJIN_INNER="1",
                          CODETEAM_MANIFEST=str(tmp_path / "team.toml"))
    assert cmd_test_one(["Kit"], ports=zone_ports) == 6
    assert capsys.readouterr().out == "test-one: Kit: the filter selected no test\n"
    assert not zone_ports.proc.processes
