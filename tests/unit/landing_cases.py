"""One in-memory worktree for the landing tests."""

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.fakes.ccjin import Check, FakeJin
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.launchd import FakeLaunchctl
from dan.fakes.proc import FakeProc
from dan.fakes.team import RequestTeam
from dan.testing.landing_folders import folder_case


def memory():
    clock = FakeClock()
    files = FakeFiles("/repo", "/repo/bin", "/repo/zone", "/tree", "/gitdir", clock=clock)
    proc = FakeProc(clock, files=files)
    launchd = FakeLaunchctl(clock)
    launchd.files = files
    return SimpleNamespace(
        files=files,
        clock=clock,
        proc=proc,
        launchd=launchd,
        uid=501,
        here=Path("/repo/bin"),
        python="/bin/python",
        environment=dict,
        emit=print,
        stderr=lambda: sys.stderr,
    )


def scope_team(selector=None):
    values = {"rit_selector": selector}
    return SimpleNamespace(
        zones={"owner": ["src", "tests/unit/land-*.py"], "caller": ["caller"], "other": ["other"]},
        m={
            "lanes": [
                {"name": "owner", "path": "src"},
                {"name": "caller", "path": "caller"},
                {"name": "other", "path": "other"},
            ]
        },
        cfg={},
        c=lambda key, default=None: values.get(key, default),
    )


class ScriptedJin(FakeJin):
    def __init__(self, clock, proofs):
        super().__init__(clock, {})
        self.proofs = iter(proofs)

    def prove(self, root, *, level, base=None, within=None, env=None):
        self.calls.append(("prove", root, level, base, within, env))
        return next(self.proofs)


PROOF_0 = {
    "exit": 0, "inventory": 0, "answered": 0, "ran": 0, "remaining": 0,
    "tests": [], "refusal": None, "findings": [], "feedback": [],
}
PROOF_3 = {
    "exit": 3, "inventory": 0, "answered": 0, "ran": 0, "remaining": 0,
    "tests": [], "refusal": "unable to run tests", "findings": [], "feedback": [],
}
PROOF_3_OBJECT = {
    "exit": 3, "inventory": 0, "answered": 0, "ran": 0, "remaining": 0,
    "tests": [], "refusal": {"message": "unable to run tests", "files": ["a.py"]}, "findings": [], "feedback": [],
}
PROOF_4_OBJECT = {
    "exit": 4, "inventory": 0, "answered": 0, "ran": 0, "remaining": 0,
    "tests": [], "refusal": {"message": "unable to run tests", "files": ["a.py"]}, "findings": [], "feedback": [],
}
PROOF_5 = {
    "exit": 5, "inventory": 0, "answered": 0, "ran": 0, "remaining": 1,
    "tests": [], "refusal": None, "findings": [], "feedback": [],
}


@pytest.fixture
def case():
    ports = folder_case(here=Path("/bin"), find_tool=lambda name: (name, []), output=print)
    team = RequestTeam(ports)
    team.lab = False
    team.m = {"land": {"jin": 2}, "env": {"TMPDIR": "/tmp", "GROUP": "old", "CODETEAM_TEST_GROUP": "old"}}
    ports.jin = FakeJin(ports.clock, {"suite": Check(("src",), lambda inputs: inputs.get("src") == "ok")})
    ports.jin.files["src"] = "ok"
    return ports, team
