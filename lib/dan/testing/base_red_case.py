from pathlib import Path
from unittest.mock import Mock

import pytest

from dan.fakes.ccjin import FakeJin
from dan.landing.land_files import INTEGRATION_FOLDER, LANDING_FILE, POSITIONS_FILE
from dan.landing.publication import gate
from dan.model.process import Result
from dan.testing.landing_folders import landing_case  # noqa: F401


def _rev_parse(call):
    assert call.argv[1:4] == ("rev-parse", "-q", "--verify"), call.argv
    return 0, Result(0, call.argv[4].removesuffix("^{commit}").encode() + b"\n")


@pytest.fixture
def base_red_case(landing_case, monkeypatch):
    ports, team = landing_case
    team.m = {"base": "main", "land": {"jin": 2, "seed_index": False}, "env": {"TMPDIR": "/tmp"}}
    team.zones = {"app": ["tests/app"]}
    team.lab = False
    ports.output = print
    ports.error = print
    ports.here = Path("/bin")
    ports.files.ensure_folder(team.repo / ".git")
    team.save_record(team.dir / "ccwuji-setup.json", {})
    ports.proc.programs["git"] = _rev_parse
    monkeypatch.setattr("dan.landing.landing.require_intact.still_landed", lambda p, t, record: record)
    ports.jin = FakeJin(ports.clock, {})
    ports.jin.files = {"tests/app/test_red.py": "base-content"}
    ports.jin.results = {
        ("tests/app/test_red.py::test_base_red", (("tests/app/test_red.py", "base-content"),)):
            ("base-result", "fail", 0),
    }
    git, repo = ports.git_history, str(team.repo)
    git.init(repo)
    git.working(repo).files["tests/app/test_red.py"] = b"base-content"
    git.stage(repo)
    base = git.commit(repo, "base")
    folder = team.root / INTEGRATION_FOLDER
    ports.files.ensure_folder(folder)
    git.add_worktree(repo, str(folder), base, branch=team.integration)
    git.working(str(folder)).files["tests/app/test_red.py"] = b"landing-content"
    git.stage(str(folder))
    tip = git.commit(str(folder), "landing")
    ports.history.wuji.trees[tip] = {}
    monkeypatch.setattr(gate, "integration_tip", lambda *_: tip)
    ports.history.reset_integration = Mock(return_value=base)
    ports.history.publish = Mock(side_effect=RuntimeError("publish reached"))
    rec = {"change_id": "A", "zone": "app", "commit": "squash", "base": base,
           "position": tip, "result_ids": ["landing-result"], "changed": []}
    team.save_record(team.dir / LANDING_FILE, rec)
    team.save_record(team.dir / POSITIONS_FILE, {"refs": {"refs/heads/main": base,
                                                           "refs/heads/integration": tip}})
    ports.files.ensure_folder(team.dir / "approvals")
    team.save_record(team.dir / "approvals/squash.json", {"commit_id": "squash", "zone": "app"})
    return ports, team, rec, folder
