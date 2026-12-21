# codechi:test zit
from pathlib import Path

import pytest

from dan.fakes.team import RequestTeam
from dan.landing.checks.proof import request_gate
from dan.landing.folders.zit import _gate
from dan.landing.review.findings import all_findings
from dan.testing.landing_folders import folder_case


TEST_ID = "tests/unit/test_x.py::test_y"


class RootJin:
    def __init__(self, git, candidate, base_red):
        self.git = git
        self.candidate = candidate
        self.base_red = base_red
        self.calls = []

    def prove(self, root, *, level, base=None, within=None, env=None):
        root = Path(root)
        candidate = root == self.candidate
        commit = None if candidate else self.git.resolve(str(root))
        self.calls.append((root, level, base, commit))
        failed = candidate or self.base_red
        row = {"test": TEST_ID, "result_id": "result-1", "outcome": "fail" if failed else "pass",
               "seconds": 0.0, "answered": True, "disputed": False}
        return {"exit": int(failed), "inventory": 1, "answered": 1, "ran": 0, "remaining": 0,
                "tests": [row], "refusal": None, "findings": [], "feedback": []}


@pytest.fixture
def base_case():
    ports = folder_case(here=Path("/bin"), find_tool=lambda name: (name, []), output=print)
    team = RequestTeam(ports)
    team.lab = False
    team.m = {"land": {"jin": 2}, "env": {"TMPDIR": "/tmp/"}, "base": "develop"}
    team.zones = {"app": ["tests/unit"]}
    git, repo = ports.git_history, str(team.repo)
    git.init(repo)
    git.working(repo).files["src"] = b"base"
    git.stage(repo)
    base = git.commit(repo, "base")
    git.create_branch(repo, "develop", base)
    git.working(repo).files["src"] = b"zone"
    git.stage(repo)
    tip = git.commit(repo, "zone")
    for folder in (Path("/request"), Path("/zone")):
        ports.files.ensure_folder(folder)
        git.add_worktree(repo, str(folder), tip, detached=True)
    return ports, team, base, tip


@pytest.mark.parametrize("base_red", [True, False], ids=["base-red", "change-red"])
def test_request_gate_base_reds(base_case, base_red, capsys):
    ports, team, _, tip = base_case
    ports.jin = RootJin(ports.git_history, Path("/request"), base_red)
    rec = {"tree": "/request", "wo": "R"}
    for _ in range(2 if base_red else 1):
        try:
            request_gate(ports, team, rec, tip)
            exit_code = None
        except SystemExit as error:
            exit_code = error.code
        assert exit_code == (None if base_red else 1)
    stderr = capsys.readouterr().err
    if not base_red:
        assert "not-joined R" in stderr and TEST_ID in stderr
    rows = list(all_findings(team, ports=ports))
    if base_red:
        assert len(rows) == 1
        assert {key: rows[0][key] for key in ("by", "state", "kind", "where", "zone")} == {
            "by": "base-red", "state": "open", "kind": "test", "where": TEST_ID, "zone": "app"
        }
        assert len(team.notifications) == 1
        recipient, kind, text = team.notifications[0]
        assert (recipient, kind) == ("Coord-app", "REQUEST")
        assert text.startswith(f"FIX-FORWARD {rows[0]['id']} |")
    else:
        assert rows == [] and team.notifications == []
    assert [call[3] for call in ports.jin.calls if call[0] != Path("/request")] == [tip] * (2 if base_red else 1)
    assert all(call[1:3] == ("zut", tip) for call in ports.jin.calls if call[0] == Path("/request"))


@pytest.mark.parametrize("base_red", [True, False], ids=["base-red", "change-red"])
def test_g4_base_reds(base_case, base_red):
    ports, team, base, tip = base_case
    ports.jin = RootJin(ports.git_history, Path("/zone"), base_red)
    for _ in range(2 if base_red else 1):
        assert (_gate(ports, team, Path("/zone"), "app", (tip, ()), {}) is None) is base_red
    rows = list(all_findings(team, ports=ports))
    if base_red:
        assert len(rows) == 1
        assert {key: rows[0][key] for key in ("by", "state", "kind", "where", "zone")} == {
            "by": "base-red", "state": "open", "kind": "test", "where": TEST_ID, "zone": "app"
        }
        assert len(team.notifications) == 1
        recipient, kind, text = team.notifications[0]
        assert (recipient, kind) == ("Coord-app", "REQUEST")
        assert text.startswith(f"FIX-FORWARD {rows[0]['id']} |")
    else:
        assert rows == [] and team.notifications == []
    assert [call[3] for call in ports.jin.calls if call[0] != Path("/zone")] == [base] * (2 if base_red else 1)
    assert all(call[1] == "zit" for call in ports.jin.calls if call[0] == Path("/zone"))
