"""Use a private Jin store and disposable pytest projects. Recording belongs to fixture setup only."""
import json
import os
import shutil
import subprocess

import pytest

from dan.adapters.ccjin import Ccjin, Cjin
from dan.adapters.proc import ProcAdapter
from dan.contracts.program.repo import checkout, commit, executable
from dan.fakes.ccjin import Check, FakeJin, FakeReceiptJin
from dan.fakes.clock import FakeClock
from dan.fakes.proc import FakeProc
from dan.model.process import Result


LEGACY = """[[check]]
id = "example"
kind = "command"
level = "unit"
run = ["/bin/sh", "-c", "grep -q 'assert True' tests/test_one.py"]
covers = ["tests/"]
"""
CURRENT = """[[runner]]
name = "suite"
kind = "pytest"
roots = ["tests"]
"""


def _memory(name, tmp_path):
    path = "tests/test_one.py"
    check = Check(("tests",), lambda files: "assert True" in files[path])
    commands = {("grep", "-q", "assert True", path): check}
    jin = (FakeReceiptJin(FakeClock(), {"example": check}, commands=commands) if name == "receipts"
           else FakeJin(FakeClock(), {"tests/test_one.py::test_ok": check}))

    def edit_memory(value):
        jin.files[path] = f"def test_ok(): assert {value}\n"

    edit_memory(True)
    jin.commit(tmp_path)
    return jin, tmp_path, edit_memory, lambda: jin.commit(tmp_path)


def _seed(tmp_path_factory, git_seed, name):
    legacy = name == "ccjin"
    binary = executable((os.getenv("ZONE_CCJIN", "").strip() or name) if legacy else name)
    base = tmp_path_factory.mktemp(name)
    with pytest.MonkeyPatch.context() as patch:
        root = checkout(git_seed, base, patch)
        (root / "tests").mkdir()
        (root / "tests/test_one.py").write_text("def test_ok(): assert True\n")
        (root / "jin.toml").write_text(LEGACY if legacy else CURRENT)
        commit(root)
    return binary, root


@pytest.fixture(scope="session")
def cjin_seed(tmp_path_factory, git_seed):
    return _seed(tmp_path_factory, git_seed, "cjin")


@pytest.fixture(scope="session")
def recorded_seed(tmp_path_factory, cjin_seed):
    binary, seed = cjin_seed
    with pytest.MonkeyPatch.context() as patch:
        root = checkout(seed, tmp_path_factory.mktemp("recorded"), patch)
        subprocess.run([binary, "prove", "--record", "--json"], cwd=root, check=True)
    return binary, root


@pytest.fixture(scope="session")
def receipt_seed(tmp_path_factory, git_seed):
    return _seed(tmp_path_factory, git_seed, "ccjin")


def _project(request, tmp_path, monkeypatch):
    if request.param in ("memory", "receipts"):
        return _memory(request.param, tmp_path)
    legacy = request.param == "ccjin"
    binary, seed = request.getfixturevalue("receipt_seed" if legacy else "recorded_seed")
    root = checkout(seed, tmp_path, monkeypatch)
    if not legacy:
        # Copy the recorded inventory with its matching Git history. Each proof
        # gets a private database, including the CLI's tool links and bytecode.
        shutil.copytree(seed.parent / "XDG_STATE_HOME", tmp_path / "XDG_STATE_HOME", symlinks=True)

    def edit(value):
        (root / "tests/test_one.py").write_text(f"def test_ok(): assert {value}\n")

    return (Ccjin if legacy else Cjin)(ProcAdapter(), binary), root, edit, lambda: commit(root)


project = pytest.fixture(name="project", params=["cjin", "memory"])(_project)
receipts = pytest.fixture(name="receipts", params=["ccjin", "receipts"])(_project)


@pytest.fixture
def broken_jin(tmp_path):
    proc = FakeProc(FakeClock())

    def echo(call):
        return 0, Result(0, " ".join(call.argv[1:]).encode())

    proc.programs["echo"] = echo
    return (Cjin(proc, str(tmp_path / "absent")), Cjin(proc, "echo"))


@pytest.fixture(params=["cjin", "memory"])
def unrecorded(request, tmp_path, monkeypatch):
    if request.param == "memory":
        return FakeJin(FakeClock(), {}, recorded=False), tmp_path
    binary, seed = request.getfixturevalue("cjin_seed")
    root = checkout(seed, tmp_path, monkeypatch)
    return Cjin(ProcAdapter(), binary), root


@pytest.fixture(params=["cjin", "memory"])
def batched(request, tmp_path):
    # Exercise the CLI transport without spawning a pytest interpreter per inventory row.
    clock = FakeClock()
    check = Check(("tests",), lambda files: files["tests/all"])
    store = FakeJin(clock, {f"test_{i}": check for i in range(61)})
    store.files["tests/all"] = True
    if request.param == "memory":
        return store, tmp_path

    def command(call):
        binary, verb, *paths, flag = call.argv
        assert (binary, flag, call.cwd) == ("cjin", "--json", str(tmp_path))
        if verb == "tests-for":
            rows = store.tests_for(tmp_path, paths)
            answer = {"version": 1, "tests": [dict(row, time=clock.now()) for row in rows]}
            return 0, Result(0, json.dumps(answer).encode())
        assert not paths
        action = {"prove": store.prove, "proven": store.proven}[verb]
        proof = action(tmp_path)
        return 0, Result(proof["exit"], json.dumps(proof).encode())

    proc = FakeProc(clock)
    proc.programs["cjin"] = command
    return Cjin(proc, "cjin"), tmp_path


@pytest.fixture
def observed_jin():
    proc = FakeProc(FakeClock())
    seen = []

    def record(invocation):
        seen.append(list(invocation.argv))
        return 0, Result(0, b'{"verb": "run", "exit": 0}')

    proc.programs["ccjin"] = record
    return Ccjin(proc, "ccjin"), seen


@pytest.fixture(params=["cli", "memory"])
def receipt_client(request):
    clock = FakeClock()
    if request.param == "memory":
        return FakeReceiptJin(clock)
    return Ccjin(FakeProc(clock), "ccjin")
