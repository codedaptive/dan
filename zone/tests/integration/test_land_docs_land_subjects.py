# codechi:test zit
import os
import subprocess
from contextlib import nullcontext
from functools import partial
from types import SimpleNamespace
from unittest.mock import Mock, call

from dan.adapters.files import LocalFiles
from dan.adapters.proc import ProcAdapter
from dan.fakes.team import RequestTeam
from dan.landing.approval.storage import approved_commit
from dan.landing.documents.docs_land import cmd_docs_land
from dan.landing.publication.followups import commit_header
from dan.testing.landing_folders import folder_case


def test_docs_land_ignores_other_zones_commits_behind_first_parent(tmp_path, monkeypatch):
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_AUTHOR_NAME", "Test")
    monkeypatch.setenv("GIT_AUTHOR_EMAIL", "test@example.invalid")
    monkeypatch.setenv("GIT_COMMITTER_NAME", "Test")
    monkeypatch.setenv("GIT_COMMITTER_EMAIL", "test@example.invalid")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("PATH", os.environ["PATH"])
    monkeypatch.delenv("MAKEFILES", raising=False)

    ports = folder_case()
    ports.files = LocalFiles()
    ports.proc = ProcAdapter()
    ports.environment = lambda: dict(os.environ)
    team = RequestTeam(ports, root=tmp_path)
    team.m["land"] = {"enabled": True}

    def git(*args):
        return subprocess.run(["git", *args], cwd=team.repo, capture_output=True, text=True, check=True).stdout.strip()

    git("init", "-b", "develop")
    git("commit", "--allow-empty", "-m", "base")
    base = git("rev-parse", "HEAD")
    git("commit", "--allow-empty", "-m", "buildq: other zone's change")
    develop = git("rev-parse", "HEAD")
    (team.repo / "notes.md").write_text("Documentation update\n")
    git("add", "notes.md")
    tree = git("write-tree")
    source = git("commit-tree", tree, "-p", develop, "-m", "docs: follow squash y")
    squash = git("commit-tree", tree, "-p", develop, "-p", source, "-m", "docs: land docs-follow-107")
    team.save_wo({"wo": "docs-follow-107", "zone": "orc", "zone_boundary": base})
    ports.workflow = SimpleNamespace(
        zit_lock=Mock(return_value=nullcontext()),
        codeteam_ccwuji=Mock(return_value={"change_id": "change-1", "commit": squash}),
    )
    ports.history_git = lambda args, folder: subprocess.run(
        ["git", *args], cwd=folder, capture_output=True, text=True, check=True
    )
    ports.commit_header = partial(commit_header, ports)
    ports.history.would_merge = Mock(return_value=SimpleNamespace(clean=True))
    ports.output = Mock()
    ports.error = Mock()
    ports.docs_queue = Mock()

    exit_code = None
    try:
        cmd_docs_land(ports, team, SimpleNamespace(wo="docs-follow-107", job=7))
    except SystemExit as error:
        exit_code = error.code

    assert exit_code is None
    assert approved_commit(ports, team, "docs:docs-follow-107") == squash
    assert ports.workflow.codeteam_ccwuji.call_args_list == [
        call(["squash", "orc", "--only", "docs-follow-107", "--message=docs: land docs-follow-107"], team.repo)
    ]
