from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.proc import FakeProc
from dan.landing.landing.cargo import cargo_lock_resolution
from dan.model.process import Result


@pytest.mark.parametrize(
    "path, listing, expected_resolution, expected_cargo",
    [
        pytest.param("Cargo.lock", "missing", "resolved-commit", [None], id="missing"),
        pytest.param("Cargo.lock", "unreadable", None, [], id="unreadable"),
        pytest.param(
            "a" * 300 + "/Cargo.lock", "present", "resolved-commit",
            ["base lock contents\n"], id="long-path",
        ),
    ],
)
def test_cargo_lock_resolution(path, listing, expected_resolution, expected_cargo, shared_files):
    proc = FakeProc(FakeClock(), files=shared_files)
    ports = SimpleNamespace(
        proc=proc, files=shared_files, env={}, environment=dict, emit=print, stderr=lambda: None,
    )
    team = SimpleNamespace(repo=Path("/repo"))
    seen = []

    def git(call):
        args = call.argv[1:]
        if args[0] == "--literal-pathspecs":
            args = args[1:]
        command = args[0]
        if command == "merge-tree":
            return 0, Result(1, f"merge-tree\0{path}\0\0".encode())
        if command == "checkout-index":
            root = Path(next(arg.split("=", 1)[1] for arg in args if arg.startswith("--prefix=")))
            shared_files.ensure_folder((root / path).parent)
            shared_files.write_text(root / path, "conflicted lock\n")
            return 0, Result(0)
        if command == "show":
            return 0, Result(128)
        if command == "ls-tree":
            if listing == "unreadable":
                return 0, Result(128)
            if listing == "present":
                return 0, Result(0, f"100644 blob base-oid\t{path}\0".encode())
            return 0, Result(0)
        if command == "cat-file":
            return 0, Result(0, b"base lock contents\n")
        if command in ("read-tree", "update-index"):
            return 0, Result(0)
        if command == "hash-object":
            return 0, Result(0, b"generated-oid\n")
        if command == "write-tree":
            return 0, Result(0, b"resolved-tree\n")
        if command == "commit-tree":
            return 0, Result(0, b"resolved-commit\n")
        raise AssertionError(call.argv)

    def cargo(call):
        lock = Path(call.cwd) / "Cargo.lock"
        seen.append(shared_files.read_text(lock) if shared_files.exists(lock) else None)
        shared_files.write_text(lock, "generated lock\n")
        return 0, Result(0)

    proc.programs["git"] = git
    proc.programs["cargo"] = cargo

    resolution = cargo_lock_resolution(ports, team, "base", "squash", (path,))

    assert resolution == expected_resolution
    assert seen == expected_cargo
