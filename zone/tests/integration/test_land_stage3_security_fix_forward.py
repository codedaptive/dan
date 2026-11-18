"""Rule 12 through the real v5.4 review and finding records: a security finding is raised to the orchestrator as a
fix-forward when it is filed (notify_finding, D552) and holds nothing; other findings still hold."""
import importlib.machinery
import importlib.util
import json
import os
import shlex
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[3]
pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="repo integration group only",
)


@pytest.fixture
def review(tmp_path, monkeypatch):
    monkeypatch.setenv("SSH_AUTH_SOCK", str(tmp_path / "socket"))
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "build-queue"))
    monkeypatch.delenv("CODETEAM_BUILDQ_LAUNCH", raising=False)
    monkeypatch.setenv("CODETEAM_SESSION", "Kong")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_AUTHOR_NAME", "fixture")
    monkeypatch.setenv("GIT_AUTHOR_EMAIL", "fixture@example.invalid")
    monkeypatch.setenv("GIT_COMMITTER_NAME", "fixture")
    monkeypatch.setenv("GIT_COMMITTER_EMAIL", "fixture@example.invalid")
    loader = importlib.machinery.SourceFileLoader("cl_security_integration", str(ROOT / "bin/codeteam-land"))
    cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(cl)
    repo = tmp_path / "repo"
    repo.mkdir()
    def git(*args):
        return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True).stdout.strip()
    git("init", "-q", "-b", "main")
    (repo / "app").mkdir()
    (repo / "app/a.py").write_text("base\n")
    git("add", ".")
    git("commit", "-qm", "base")
    git("branch", "landing")
    git("branch", "integration")
    git("checkout", "-qb", "wo/app/W1")
    (repo / "app/a.py").write_text("changed\n")
    git("commit", "-qam", "work")
    tip = git("rev-parse", "HEAD")
    mail = tmp_path / "mail"
    template = "printf '%s %s %s\\n' {to} {kind} {text} >> " + shlex.quote(str(mail))
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(tmp_path / "team"))}\n'
                        f'[[lanes]]\nname = "app"\npath = "app"\n[land]\nseed_index = false\n'
                        f'orchestrator = "Skippy"\nnotify = {json.dumps(template)}\n')
    team = cl.Team(manifest)
    # The mail process is a service boundary: run the configured local sink synchronously.
    monkeypatch.setattr(cl, "spawn", lambda cmd, env=None: subprocess.run(cmd, shell=True, check=True, env=env))
    rec = {"wo": "W1", "zone": "app", "tip": tip, "tree": str(repo), "branch": "wo/app/W1"}
    cl.queue_stage3(team, [rec], {"wo": "W1", "wos": ["W1"]}, "queued")
    entry = cl.entry_path(team, "W1")
    def file(kind):
        cl.cmd_finding(team, SimpleNamespace(feature="W1", wo=["W1"], same_as=None, zone="app", where="app/a.py:1", severity=2, kind=kind, what="broken", belongs=None))
    def finish():
        cl.cmd_reviewed(team, SimpleNamespace(feature="W1"))
    return SimpleNamespace(cl=cl, team=team, entry=entry, mail=mail, file=file, finish=finish)


def test_security_finding_lands_and_is_raised_to_the_orchestrator(review):
    review.file("security")
    review.finish()
    row = json.loads((review.team.dir / "reviews/W1.json").read_text())
    assert row["state"] == "land"
    assert json.loads(review.entry.read_text())["review"] == "land"
    assert review.cl.find_finding(review.team, "W1#1")["state"] == "open"
    lines = review.mail.read_text().splitlines()
    assert len(lines) == 1
    assert lines[0].startswith("Skippy REQUEST FIX-FORWARD W1#1 | zone app | work orders W1 | sev 2 security")
    assert "holds nothing (rule 12)" in lines[0] and "Route to Coord-app as a fix-forward work order" in lines[0]


def test_security_and_spec_finding_still_hold(review):
    review.file("security")
    review.file("spec")
    review.finish()
    row = json.loads((review.team.dir / "reviews/W1.json").read_text())
    assert row["state"] == "findings"
    assert review.cl.find_finding(review.team, "W1#1")["state"] == "open"
    lines = review.mail.read_text().splitlines()
    assert any(line.startswith("Skippy REQUEST FIX-FORWARD W1#1") for line in lines)
    assert any("Stage 3 findings" in line and "W1#2" in line and "W1#1" not in line for line in lines)
