# codechi:test zit
import json
import os
import subprocess
from types import SimpleNamespace

import pytest

from dan.adapters.files import LocalFiles
from dan.adapters.git import GitAdapter
from dan.adapters.proc import ProcAdapter
from dan.runtime.api_resume.accepted import retire_approved
from dan.runtime.roles_landing import history_words
from dan.runtime.save_push_on import save_push_on


@pytest.mark.parametrize("url,switched", [
    pytest.param("https://host/o/r.git", True, id="https"),
    pytest.param("git@host:o/r.git", True, id="scp"),
    pytest.param("/srv/repos/r.git", False, id="absolute-path"),
    pytest.param("file:///srv/repos/r.git", False, id="file-url"),
    pytest.param(None, False, id="missing-remote"),
    pytest.param("bare", False, id="local-bare"),
])
def test_save_push_on(tmp_path, url, switched):
    repo = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    if url == "bare":
        bare = tmp_path / "bare.git"
        subprocess.run(["git", "init", "--bare", "-q", str(bare)], check=True)
        url = str(bare)
    if url is not None:
        subprocess.run(["git", "-C", str(repo), "remote", "add", "mirror", url], check=True)
    git = GitAdapter(ProcAdapter(), LocalFiles(), env=dict(os.environ))
    team = SimpleNamespace(repo=repo, m={"heads_remote": "mirror", "v2": {"save_push": True}})
    assert save_push_on(git, team) is switched
    assert ('`ccwuji save-push "<sentence>"`' in history_words(git, team)["lead_verbs"]) is switched


def test_retire_approved_switched_keeps_mirror_branch(init_git_team, tmp_path, monkeypatch):
    _, git, make = init_git_team
    session, team = make(extra='heads_remote = "origin"\n[v2]\nsave_push = true\n')
    mirror = tmp_path / "mirror.git"
    subprocess.run(["git", "init", "--bare", "-q", str(mirror)], check=True)
    git("remote", "add", "origin", "https://host/o/r.git")
    git("remote", "set-url", "--push", "origin", str(mirror))
    git("branch", "unit/runtime/item")
    git("push", "-q", "origin", "unit/runtime/item")
    record = {"features": {"item": {"approved": True, "lanes": ["runtime"]}}}
    team.team_file.parent.mkdir(parents=True, exist_ok=True)
    team.team_file.write_text(json.dumps(record))
    trace = tmp_path / "git-trace"
    monkeypatch.setenv("GIT_TRACE", str(trace))

    assert retire_approved(session, team, record, False) == 1
    assert git("branch", "--list", "unit/runtime/item") == ""
    assert subprocess.run(["git", "-C", str(mirror), "show-ref", "--verify", "refs/heads/unit/runtime/item"],
                          capture_output=True).returncode == 0
    assert not any("git push" in line and "--delete" in line for line in trace.read_text().splitlines())
