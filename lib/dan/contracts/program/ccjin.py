"""Use a private Jin store and disposable pytest projects. Recording belongs to fixture setup only."""
import os
import subprocess

import pytest

from dan.adapters.ccjin import Ccjin, Cjin
from dan.adapters.proc import ProcAdapter
from dan.contracts.program.repo import commit, executable, repository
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


def _project(name, tmp_path, monkeypatch):
    if name in ("memory", "receipts"):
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
    binary = executable((os.getenv("ZONE_CCJIN", "").strip() or name) if name == "ccjin" else name)
    root = repository(tmp_path, monkeypatch)
    (root / "tests").mkdir()
    source = root / "tests/test_one.py"

    def edit(value):
        source.write_text(f"def test_ok(): assert {value}\n")

    edit(True)
    legacy = name == "ccjin"
    (root / "jin.toml").write_text(LEGACY if legacy else CURRENT)
    commit(root)
    if not legacy:
        subprocess.run([binary, "prove", "--record", "--json"], cwd=root, check=True)
    return (Ccjin if legacy else Cjin)(ProcAdapter(), binary), root, edit, lambda: commit(root)


@pytest.fixture(params=["cjin", "memory"])
def project(request, tmp_path, monkeypatch):
    return _project(request.param, tmp_path, monkeypatch)


@pytest.fixture(params=["ccjin", "receipts"])
def receipts(request, tmp_path, monkeypatch):
    return _project(request.param, tmp_path, monkeypatch)


@pytest.fixture
def broken_jin(tmp_path):
    return (Cjin(ProcAdapter(), str(tmp_path / "absent")), Cjin(ProcAdapter(), executable("echo")))


def _inventory(name, tmp_path, monkeypatch, count, recorded):
    if name == "memory":
        check = Check(("tests",), lambda files: files["tests/all"])
        jin = FakeJin(FakeClock(), {f"test_{i}": check for i in range(count)}, recorded=recorded)
        jin.files["tests/all"] = True
        return jin, tmp_path
    binary = executable("cjin")
    root = repository(tmp_path, monkeypatch)
    (root / "jin.toml").write_text(CURRENT)
    (root / "tests").mkdir()
    path = root / "tests/test_one.py"
    source = "".join(f"def test_{i}(): assert True\n" for i in range(count))
    path.write_text(source)
    commit(root)
    if recorded:
        for _ in range(2):
            result = subprocess.run([binary, "prove", "--record", "--json"], cwd=root, check=False)
            if result.returncode != 5:
                result.check_returncode()
                break
        else:
            pytest.fail("Jin did not finish recording 61 tests in two batches")
        path.write_text(source.replace("assert True", "assert 1"))
    return Cjin(ProcAdapter(), binary), root


@pytest.fixture(params=["cjin", "memory"])
def unrecorded(request, tmp_path, monkeypatch):
    return _inventory(request.param, tmp_path, monkeypatch, 1, False)


@pytest.fixture(params=["cjin", "memory"])
def batched(request, tmp_path, monkeypatch):
    return _inventory(request.param, tmp_path, monkeypatch, 61, True)


@pytest.fixture
def observed_jin():
    proc = FakeProc(FakeClock())
    seen = []

    def record(invocation):
        seen.append(list(invocation.argv))
        return 0, Result(0, b'{"verb": "run", "exit": 0}')

    proc.programs["ccjin"] = record
    return Ccjin(proc, "ccjin"), seen
