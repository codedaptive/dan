"""Private Git project for the CLI, and a scripted process for continuation exits."""
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.adapters.ccjin import Ccjin
from dan.adapters.files import LocalFiles
from dan.adapters.proc import ProcAdapter
from dan.buildq.slot.client import real_tool
from dan.contracts.program.repo import checkout, commit, executable, git
from dan.fakes.ccjin import Check, FakeJin
from dan.fakes.clock import FakeClock
from dan.fakes.proc import FakeProc
from dan.model.errors import ToolNotFound
from dan.model.process import Result


@pytest.fixture(params=["ccjin", "memory"])
def project(request, git_seed, tmp_path, monkeypatch):
    if request.param == "memory":
        return FakeJin(FakeClock(), {
            "test_a": Check((), lambda _: True),
            "test_b": Check((), lambda _: False, level="zit"),
        }, indexed=False), tmp_path
    binary = _real_ccjin()
    root = checkout(git_seed, tmp_path, monkeypatch)
    (root / "jin.toml").write_text(f'''levels = ["zut", "zit", "rit"]
[[zone]]
name = "example"
paths = ["tests"]
[[runner]]
name = "suite"
kind = "pytest"
program = "{sys.executable}"
roots = ["tests"]
''')
    (root / "tests").mkdir()
    commit(root)
    for case, level, result in (("a", "zut", True), ("b", "zit", False)):
        (root / f"tests/test_{case}.py").write_text(f"# codechi:test {level}\ndef test_{case}(): assert {result}\n")
    git(root, "add", "tests")
    state = tmp_path / "ting-state"
    monkeypatch.setenv("CCTING_STATE_DIR", str(state))
    request.addfinalizer(lambda: _stop_ting(state))
    return Ccjin(ProcAdapter(), binary), root


def _real_ccjin():
    executable("ccjin")
    ports = SimpleNamespace(env=os.environ, home=Path.home(), root=Path(__file__).resolve().parents[4],
                            files=LocalFiles())
    try:
        return real_tool(ports, "ccjin")
    except ToolNotFound:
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


@pytest.fixture
def scripted_jin(request):
    proc = FakeProc(FakeClock())
    calls = []

    def run(call):
        calls.append(call.argv)
        code = request.param[len(calls) - 1]
        body = dict(exit=code, inventory=None, answered=0, ran=0, remaining=int(code == 5),
                    tests=[], refusal="cannot run" if code == 4 else None, findings=[], feedback=[])
        return 0, Result(code, json.dumps(body).encode())

    proc.programs["ccjin"] = run
    return Ccjin(proc, "ccjin"), calls


@pytest.fixture(params=["ccjin", "memory"])
def levels_jin(request, tmp_path):
    if request.param == "memory":
        jin = FakeJin(FakeClock(), {})

        def write(text):
            if text is not None:
                jin.jin_toml[str(tmp_path)] = text
    else:
        jin = Ccjin(FakeProc(FakeClock()), "ccjin")

        def write(text):
            if text is not None:
                (tmp_path / "jin.toml").write_text(text)

    return jin, tmp_path, write


@pytest.fixture(params=["ccjin", "memory"])
def queueless_jin(request, tmp_path):
    if request.param == "memory":
        return FakeJin(FakeClock(), {}, queue_available=False), tmp_path
    proc = FakeProc(FakeClock())
    proc.programs["ccjin"] = lambda _: (
        0, Result(1, b"", b"codeteam-slot: build queue unavailable (the runner is not alive)\n")
    )
    return Ccjin(proc, "ccjin"), tmp_path
