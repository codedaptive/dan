import io
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.adapters.files import LocalFiles
from dan.adapters.git import GitAdapter
from dan.adapters.proc import ProcAdapter
from dan.runtime.planning import Planning


@pytest.fixture
def setup_question(tmp_path: Path, session: str, manifest_extra: str, backend: str,
                   questions: str) -> tuple[list[str], dict[str, str]]:
    root = Path(__file__).resolve().parents[3]
    manifest = tmp_path / "sample.toml"
    manifest.write_text(
        f'product = "sample"\nworktree_root = "{tmp_path}"\norc_agent = "repo-orchestrator"\n'
        + manifest_extra + '\n[[assistants]]\nname = "reader"\nagent = "security-reviewer"\n'
    )
    machine = tmp_path / ".codeteam/machine.toml"
    machine.parent.mkdir()
    machine.write_text(f'[memory.policy]\ncatalog = "{tmp_path}/catalog"\n')
    policy = tmp_path / "catalog/products/sample/memory-access.toml"
    policy.parent.mkdir(parents=True)
    policy.write_text('[memory-access.repo-orchestrator]\nrepo = "read-write"\n\n'
                      '[memory-access.security-reviewer]\nrepo = "read"\n')
    if backend:
        ledger = tmp_path / "team/ledger"
        ledger.mkdir(parents=True)
        (ledger / "memory-backend").write_text(backend)
    if questions:
        team = tmp_path / "team"
        team.mkdir(exist_ok=True)
        (team / "questions.md").write_text(questions)
    env = os.environ | {
        "CODETEAM_SESSION": session,
        "CODETEAM_TEAM": "sample",
        "HOME": str(tmp_path),
        "PYTHONPATH": os.pathsep.join((str(root / "lib"), os.environ.get("PYTHONPATH", ""))),
    }
    return [sys.executable, str(root / "bin/codeteam-question"), str(manifest)], env


class PlanRepo:
    def __init__(self, tmp_path):
        self.tree = tmp_path / "repo"
        self.tree.mkdir()
        self.git("init", "-b", "develop")
        self.git("config", "user.name", "Test User")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.git("commit", "--allow-empty", "-m", "base")
        self.base = self.git("rev-parse", "HEAD")
        self.git("branch", "zone/cli")

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.tree), *args], check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, names, message, trailers):
        for name in names:
            (self.tree / name).write_text(message)
        self.git("add", *names)
        args = ["commit", "-m", message]
        if trailers:
            args.extend(["-m", "\n".join(f"Wuji-Request: {value}" for value in trailers)])
        self.git(*args)


@pytest.fixture
def plan_repo(tmp_path):
    return PlanRepo(tmp_path)


@pytest.fixture
def plan_setup(tmp_path, plan_repo):
    record = {"tree": str(plan_repo.tree), "zone": "cli", "base": plan_repo.base}
    path = tmp_path / "land" / "wo" / "job.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(record))
    out, err = io.StringIO(), io.StringIO()
    ports = SimpleNamespace(files=LocalFiles(), proc=ProcAdapter(), env=dict(os.environ), history=Mock(),
                            git=GitAdapter(ProcAdapter(), LocalFiles(), env=dict(os.environ), history=True),
                            stdout=lambda: out, stderr=lambda: err)
    planning = Planning(ports)
    planning.plan_findings = Mock(return_value=[])
    planning.plan_walls = Mock(return_value=[])
    team = SimpleNamespace(root=tmp_path, product="demo", manifest=tmp_path / "m.toml",
                           m={"land": {"enabled": True}})
    return planning, team, record, out, err
