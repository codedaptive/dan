from contextlib import nullcontext
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.proc import FakeProc
from dan.landing.landing.cargo import cargo_lock_resolution, land_on_lock_regen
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
def test_cargo_lock_resolution(path, listing, expected_resolution, expected_cargo, shared_files, capsys):
    proc = FakeProc(FakeClock(), files=shared_files)
    ports = SimpleNamespace(
        proc=proc, files=shared_files, env={}, environment=dict, emit=print, stderr=lambda: sys.stderr,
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
            revision = args[args.index("-z") + 1]
            if revision == "base" and listing == "unreadable":
                return 0, Result(128)
            if revision == "base" and listing == "missing":
                return 0, Result(0)
            oid = {"base": "base-oid", "squash": "squash-oid"}[revision]
            return 0, Result(0, f"100644 blob {oid}\t{path}\0".encode())
        if command == "cat-file":
            return 0, Result(0, {
                "base-oid": b"base lock contents\n",
                "squash-oid": b"squash lock contents\n",
            }[args[-1]])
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

    with pytest.raises(SystemExit) if listing == "unreadable" else nullcontext() as failure:
        resolution = cargo_lock_resolution(ports, team, "base", "squash", (path,))

    if listing == "unreadable":
        assert failure.value.code == 5
        assert any(path in line and "base" in line for line in capsys.readouterr().err.splitlines())
    else:
        assert resolution == expected_resolution
    assert seen == expected_cargo


@pytest.mark.parametrize("case", ["unreadable", "cargo-fails"])
def test_land_on_lock_regen(case, shared_files, capsys):
    proc = FakeProc(FakeClock(), files=shared_files)
    ports = SimpleNamespace(
        proc=proc, files=shared_files, env={}, environment=dict, emit=print, stderr=lambda: sys.stderr,
    )
    team = SimpleNamespace(repo=Path("/repo"))
    landing = SimpleNamespace(landed=False, conflicts=("Cargo.lock",))
    cargo_calls = []

    def git(call):
        args = call.argv[1:]
        if args[0] == "--literal-pathspecs":
            args = args[1:]
        if args[0] == "merge-tree":
            return 0, Result(1, b"tree\0Cargo.lock\0\0")
        if args[0] == "ls-tree":
            return 0, Result(128 if case == "unreadable" else 0)
        if args[0] == "show":
            return 0, Result(128)
        if args[0] in ("read-tree", "checkout-index"):
            return 0, Result(0)
        raise AssertionError(call.argv)

    def cargo(call):
        cargo_calls.append(call.argv)
        return 0, Result(1)

    proc.programs["git"] = git
    proc.programs["cargo"] = cargo
    if case == "unreadable":
        with pytest.raises(SystemExit) as failure:
            land_on_lock_regen(ports, team, Path("/folder"), "base", "squash", landing)
        assert failure.value.code == 5
        assert any("Cargo.lock" in line and "base" in line for line in capsys.readouterr().err.splitlines())
        assert cargo_calls == []
    else:
        assert land_on_lock_regen(ports, team, Path("/folder"), "base", "squash", landing) is landing
        assert cargo_calls
