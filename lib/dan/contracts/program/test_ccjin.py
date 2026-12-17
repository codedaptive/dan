import subprocess
"""Private Git project for the CLI, and a scripted process for continuation exits."""
import json
import sys

import pytest

from dan.adapters.ccjin import Ccjin
from dan.adapters.proc import ProcAdapter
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
    binary = executable("ccjin")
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
    # Jin asks Ting for reach and levels. A test's Ting is its own: a private state folder, never the machine's server.
    state = tmp_path / "ting-state"
    monkeypatch.setenv("CCTING_STATE_DIR", str(state))
    subprocess.run([executable("ccting"), "init", "-y", str(root)], check=True, capture_output=True, timeout=120)
    request.addfinalizer(lambda: _stop_ting(state))
    return Ccjin(ProcAdapter(), binary), root


def _stop_ting(state):
    """End the Ting server and builder this test started under its own state folder, and nothing else."""
    import os
    import signal
    for name in ("builder.pid", "server.pid"):
        try:
            text = (state / name).read_text()
            pid = int(text) if text.strip().isdigit() else int(__import__("json").loads(text)["pid"])
            os.kill(pid, signal.SIGTERM)
        except (OSError, ValueError, KeyError):
            pass


@pytest.fixture
def scripted_jin():
    proc = FakeProc(FakeClock())
    calls = []

    def run(call):
        calls.append(call.argv)
        code = 5 if len(calls) <= 2 else 4
        body = dict(exit=code, inventory=None, answered=0, ran=0, remaining=int(code == 5),
                    tests=[], refusal="cannot run" if code == 4 else None, findings=[], feedback=[])
        return 0, Result(code, json.dumps(body).encode())

    proc.programs["ccjin"] = run
    return Ccjin(proc, "ccjin"), calls
