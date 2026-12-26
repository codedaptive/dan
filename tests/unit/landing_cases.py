"""One in-memory worktree for the landing tests."""

import shlex
import sys
from functools import partial
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.fakes.ccjin import Check, FakeJin
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.launchd import FakeLaunchctl
from dan.fakes.proc import FakeProc
from dan.fakes.team import RequestTeam
from dan.landing.documents.jobs import DocumentationJobs
from dan.program.zone_rules import ZoneRules
from dan.testing.landing_folders import folder_case
from dan.zone.plan_legs import plan_legs


ROOT = Path("/team")
TIME = "1970-01-01T00:01:40Z"


def documentation_jobs():
    ports = folder_case()
    ports.files.ensure_folder(ROOT)
    ports.files.write_text(ROOT / "review.md", "FIX\n")
    return DocumentationJobs(ports.files, ports.clock)


def docs_landed_row(number, commit, squash, kind, job):
    return {"id": number, "time": TIME, "commit": commit, "squash": squash, "kind": kind, "job": job}


def assert_slot_command(command, slot, original, slot_class):
    def tokens(text):
        lexer = shlex.shlex(text, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        lexer.commenters = ""
        return list(lexer)

    def contains(layers, expected):
        for layer in layers:
            if any(layer[i:i + len(expected)] == expected for i in range(len(layer))):
                return True
            for token in layer:
                try:
                    nested = tokens(token)
                except ValueError:
                    continue
                if nested and nested != [token]:
                    layers.append(nested)
        return False

    outer = tokens(command)
    calls = [i for i, token in enumerate(outer) if token == str(slot)]
    assert len(calls) == 1
    i = calls[0]
    assert i > 0 and outer[i - 1] == f"CODETEAM_SLOT_CLASS={slot_class}"
    assert outer[i + 1:i + 5] == ["--always", "--", "/bin/sh", "-c"]
    assert len(outer) > i + 5
    child = tokens(outer[i + 5])
    outside = outer[:i] + outer[i + 6:]
    expected = tokens(original)
    assert contains([child], expected)
    assert not contains([outside], expected)
    assert not contains([child, outside], [str(slot)])


def bind_zone_tool(ports):
    zone_ports = SimpleNamespace(files=ports.files, rules=ZoneRules(ports.files))
    ports.zone_ports = lambda: zone_ports
    ports.zone_tool = lambda: SimpleNamespace(plan_legs=partial(plan_legs, ports=zone_ports))
    return ports


def memory():
    clock = FakeClock()
    files = FakeFiles("/repo", "/repo/bin", "/repo/zone", "/tree", "/gitdir", clock=clock)
    proc = FakeProc(clock, files=files)
    launchd = FakeLaunchctl(clock)
    launchd.files = files
    return bind_zone_tool(SimpleNamespace(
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
    ))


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
    team.m = {"land": {"enabled": True, "jin": 2}, "env": {"TMPDIR": "/tmp", "GROUP": "old", "CODETEAM_TEST_GROUP": "old"}}
    ports.jin = FakeJin(ports.clock, {"suite": Check(("src",), lambda inputs: inputs.get("src") == "ok")})
    ports.jin.files["src"] = "ok"
    return ports, team


LAYOUT = (b'top = ["app", "scratch", "README.md", "layout.toml"]\n'
          b'root = [{path="app", sources=["*.py"]}, {path=".", output=["scratch/**"]}]')


class ReachedEffect(Exception):
    pass


@pytest.fixture
def layout_case(landing_case):
    ports, team = landing_case
    git, repo = ports.git_history, str(team.repo)
    git.init(repo)
    ports.output = print
    team.m = {"base": "base", "land": {"enabled": True}}
    team.save_wo({"wo": "w", "tree": repo, "paths": ["."]})

    def make(kind, path):
        files = git.working(repo).files
        files["README.md"] = b"base"
        if kind != "no-layout":
            files["layout.toml"] = {
                "uncovered": b'top = ["app", "docs", "layout.toml"]\nroot = [{path="app", sources=["*.py"]}]',
                "invalid": b'top = [',
            }.get(kind, LAYOUT)
        if kind == "edit":
            files[path] = b"old"
        if kind == "move":
            files["app/old.py"] = b"moved"
        git.stage(repo)
        base = git.commit(repo, "base")
        if kind == "own-layout":
            files["layout.toml"] = b'top = ["scratch", "README.md", "layout.toml"]\nroot = [{path=".", output=["scratch/**"]}]'
        files[path] = files.pop("app/old.py") if kind == "move" else b"new"
        git.stage(repo)
        head = git.commit(repo, "change")
        if kind == "advanced":
            git.reset(repo, base)
            git.working(repo).files.update({"origin/only.txt": b"origin", path: b"independent"})
            git.stage(repo)
            base = git.commit(repo, "origin advanced")
        git.update_ref(repo, "refs/heads/base", base)
        git.update_ref(repo, "refs/heads/integration", base)
        git.update_ref(repo, "refs/heads/zone/app", head)
        return base, head

    return ports, team, make


def assert_refusal(output, path, tokens):
    line = next(line for line in output.splitlines() if path in line)
    for token in tokens:
        assert token in line
