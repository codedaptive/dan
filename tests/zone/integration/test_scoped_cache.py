# codechi:test zit
"""A command runs again only when the code within its recorded scope changes."""
import pytest

from dan.model.process import Result
from dan.zone.cmd_covered import cmd_covered
from dan.zone.cmd_test_run import cmd_test
from dan.zone.cmd_test_status import cmd_test_status


@pytest.fixture
def cached_project(zone_ports):
    p = zone_ports
    root = p.cwd
    repo = str(root)
    p.env = {}
    p.files.ensure_folder(root / ".git")
    p.proc.programs["mark"] = lambda call: (0, Result(0))

    def edit(name, data):
        p.files.ensure_folder((root / name).parent)
        p.files.write_atomic(root / name, data)
        p.git.working(repo).files[name] = data.encode()

    def run(scope, ran):
        calls = len(p.proc.processes)
        args = ["--cached", "--key", "k " + (scope or "whole")]
        if scope:
            args.extend(["--scope", scope])
        assert cmd_test([*args, "--", "mark"], ports=p) == 0
        assert len(p.proc.processes) == calls + int(ran)

    edit("pk/A/Package.swift", 'let p = Package(dependencies: [.package(name: "B", path: "../B")], targets: [.target(name: "A", path: "Sources/A")])')
    edit("pk/A/rust/Cargo.toml", '[lib]\npath = "src/lib.rs"\n[dependencies]\nd = { path = "../../D" }\n')
    for name in ["pk/A/a.swift", "pk/B/b.swift", "pk/C/c.swift", "pk/D/d.rs", "docs/x.md", "README.md", "scripts/run", "Makefile"]:
        edit(name, name)
    p.git.stage(repo)
    p.git.commit(repo, "init")
    return edit, run


def test_scoped_cache(cached_project, zone_ports):
    edit, run = cached_project
    swift = "pk/A"
    run(swift, True)
    run(swift, False)
    for name in ["pk/C/c.swift", "docs/x.md", "README.md", "pk/C/new.swift"]:
        edit(name, "edited")
        run(swift, False)
    assert cmd_covered([], ports=zone_ports) == 0
    edit("pk/B/b.swift", "b2")
    run(swift, True)
    edit("pk/D/d.rs", "d2")
    run(swift, False)
    edit("pk/A/rust/lib.rs", "r")
    run(swift, False)


def test_rust_dependencies(cached_project):
    edit, run = cached_project
    rust = "pk/A/rust"
    run(rust, True)
    edit("pk/D/d.rs", "d3")
    run(rust, True)
    edit("pk/A/Tests/Conformance/fx.json", "{}")
    edit("pk/A/Tests/Vectors/v.txt", "v")
    edit("pk/A/Tests/ATests.swift", "s")
    edit("pk/A/rust/tests/fx.rs", 'const FX: &str = concat!(env!("CARGO_MANIFEST_DIR"), "/../Tests/Conformance/fx.json");')
    edit("pk/A/rust/src/inc.rs", 'const V: &str = include_str!("../../Tests/Vectors/v.txt");')
    run(rust, True)
    for path in ["pk/A/Tests/Conformance/fx.json", "pk/A/Tests/Vectors/v.txt"]:
        edit(path, "changed")
        run(rust, True)
    edit("pk/A/Tests/ATests.swift", "s2")
    run(rust, False)


def test_swift_source_and_build_inputs(cached_project):
    edit, run = cached_project
    swift = "pk/A"
    run(swift, True)
    for path in ["pk/A/a.swift", "pk/A/new.swift", "scripts/run", "Makefile"]:
        edit(path, "changed")
        run(swift, True)


@pytest.mark.parametrize("scope", ["", "nomanifest"])
def test_whole_tree_fallback(cached_project, scope):
    edit, run = cached_project
    if scope:
        edit("nomanifest/z", "z")
    run(scope, True)
    edit("pk/C/c.swift", "c3")
    run(scope, True)


def test_record_files_do_not_invalidate_cache(cached_project, zone_ports):
    edit, run = cached_project
    p = zone_ports
    repo = str(p.cwd)
    records = [".test-record-t.json", "sub/deep/.test-record.json"]
    for name in records:
        edit(name, "r1")
    p.git.stage(repo, tuple(records))
    p.git.commit(repo, "records")
    run("", True)
    for name in records:
        edit(name, "r2")
        run("", False)
    new = "sub/deep/.test-record-new.json"
    edit(new, "r1")
    p.git.stage(repo, (new,))
    assert new in p.git.changed_paths(repo, staged=True)
    run("", False)
    assert cmd_test_status([], ports=p) in (0, 1)
