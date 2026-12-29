import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from dan.adapters.ccjin import Ccjin
from dan.adapters.files import LocalFiles
from dan.adapters.proc import ProcAdapter
from dan.buildq.slot.real_tool_on_path import real_tool_on_path
from dan.contracts.program.repo import checkout, commit, executable, git
from dan.fakes.ccjin import Check, FakeJin
from dan.fakes.clock import FakeClock
from dan.fakes.proc import FakeProc
from dan.model.process import Result


@pytest.fixture(params=["ccjin", "memory"])
def project(request, git_seed, tmp_path, monkeypatch):
    if request.param == "memory":
        return FakeJin(FakeClock(), {
            "test_a": Check((), lambda _: True),
            "test_b": Check((), lambda _: False, level="zit"),
        }), tmp_path
    binary = _real_ccjin()
    root = _project_root(git_seed, tmp_path, monkeypatch)
    for case, level, result in (("a", "zut", True), ("b", "zit", False)):
        (root / f"tests/test_{case}.py").write_text(f"# codechi:test {level}\ndef test_{case}(): assert {result}\n")
    git(root, "add", "tests")
    _init_ting(root, monkeypatch, request)
    return Ccjin(ProcAdapter(), binary), root


@pytest.fixture(params=["ccjin", "memory"])
def unrecorded_project(request, level, git_seed, tmp_path, monkeypatch):
    if request.param == "memory":
        return FakeJin(FakeClock(), {"test_a": Check((), lambda _: True, level="zit")}, recorded=False), tmp_path
    binary = _real_ccjin()
    roots = ("tests", "repository") if level == "rit" else ("tests",)
    root = _project_root(git_seed, tmp_path, monkeypatch, roots)
    (root / roots[-1] / "test_a.py").write_text("def test_a(): assert True\n")
    git(root, "add", roots[-1])
    _init_ting(root, monkeypatch, request)
    return Ccjin(ProcAdapter(), binary), root


def _project_root(git_seed, tmp_path, monkeypatch, roots=("tests",)):
    root = checkout(git_seed, tmp_path, monkeypatch)
    (root / "jin.toml").write_text(f'''levels = ["zut", "zit", "rit"]
[[zone]]
name = "example"
paths = ["tests"]
[[runner]]
name = "suite"
kind = "pytest"
program = "{sys.executable}"
roots = {json.dumps(roots)}
''')
    for folder in roots:
        (root / folder).mkdir()
    commit(root)
    return root


def _init_ting(root, monkeypatch, request):
    temporary = tempfile.TemporaryDirectory(dir="/tmp" if os.name == "posix" else None)
    request.addfinalizer(temporary.cleanup)
    state = Path(temporary.name)
    monkeypatch.setenv("TMPDIR", str(state))
    monkeypatch.setenv("CCTING_STATE_DIR", str(state))
    request.addfinalizer(lambda: _stop_ting(state))
    done = subprocess.run([executable("ccting"), "init", "-y", str(root)], capture_output=True, text=True,
                          errors="replace", timeout=120)
    if done.returncode != 0:
        pytest.fail(f"ccting init exited {done.returncode}: {done.stderr or done.stdout}")


def _real_ccjin():
    path = os.environ.get("PATH")
    if not path:
        pytest.skip("PATH is unset or empty; the contract needs the real ccjin on PATH")
    executable("ccjin")
    binary = real_tool_on_path(LocalFiles(), "ccjin", path)
    if binary is not None:
        return binary
    pytest.fail("only codeteam-slot wrappers of ccjin are on PATH; the contract needs the real ccjin")


def _stop_ting(state):
    """End the Ting server and builder this test started under its own state folder, and nothing else."""
    import signal
    for name in ("builder.pid", "server.pid"):
        try:
            text = (state / name).read_text()
            pid = int(text) if text.strip().isdigit() else int(__import__("json").loads(text)["pid"])
            os.kill(pid, signal.SIGTERM)
        except (OSError, ValueError, KeyError):
            pass


@pytest.fixture(params=["ccjin", "memory"])
def scripted_jin(request, tmp_path):
    if request.param == "memory":
        jin = FakeJin(FakeClock(), {"test_a": Check((), lambda _: True)})
        jin.pending = 1
        yield jin, jin.calls, ("prove", tmp_path, "rit", "main", "10m", None)
        return

    proc = FakeProc(FakeClock())
    calls = []

    def run(call):
        calls.append(call.argv)
        code = 5 if len(calls) == 1 else 4
        body = dict(exit=code, inventory=None, answered=0, ran=0, remaining=int(code == 5),
                    tests=[], refusal="cannot run" if code == 4 else None, findings=[], feedback=[])
        return 0, Result(code, json.dumps(body).encode())

    proc.programs["ccjin"] = run
    yield Ccjin(proc, "ccjin"), calls, ("ccjin", "prove", "--level", "rit", "--base", "main", "--within", "10m", "--json")
